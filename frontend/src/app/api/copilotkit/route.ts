import { NextRequest, NextResponse } from "next/server";

// BFF CopilotKit : relaie vers le backend agent (FastAPI /copilotkit,
// qui accepte {"message": "..."} ; Django via /api/agent/chat/).
// Streaming SSE : si le client envoie {"stream": true}, on relaie le flux
// SSE de Django /api/agent/chat/stream/ (avec le JWT de l'utilisateur,
// transmis par le client en header Authorization) ou, sans JWT / si
// Django est down, de FastAPI /agent/chat/stream directement.
// Aucune clé API n'est inventée : si le backend est absent, on renvoie un
// message clair au lieu d'échouer.
const AGENT_URL = process.env.AGENT_BACKEND_URL ?? "http://localhost:8001/copilotkit";
const AGENT_STREAM_URL =
  process.env.AGENT_STREAM_URL ?? "http://localhost:8001/agent/chat/stream";
const DJANGO_STREAM_URL =
  process.env.DJANGO_AGENT_URL ?? "http://localhost:8000/api/agent/chat/stream/";
// Serveur AG-UI FastAPI (POST /copilotkit/ag-ui), cible de HttpAgent.
const AG_UI_URL =
  process.env.AGENT_AGUI_URL ?? "http://localhost:8001/copilotkit/ag-ui";

// Méthodes de l'enveloppe single-route du client CopilotKit v2
// (provider useSingleEndpoint) : {method, params, body}.
const COPILOT_ENVELOPE_METHODS = new Set([
  "agent/run",
  "agent/connect",
  "agent/stop",
  "agent/suggest",
  "info",
  "threads/list",
  "threads/create",
  "threads/get",
  "threads/update",
  "threads/delete",
  "threads/clear",
  "threads/subscribe",
]);

const SSE_HEADERS = {
  "Content-Type": "text/event-stream",
  "Cache-Control": "no-cache",
  Connection: "keep-alive",
};

type HistoryItem = { role: "user" | "assistant"; content: string };

/** Nettoie l'historique reçu du client (rôles valides, texte non vide, 12 derniers). */
function cleanHistory(raw: unknown): HistoryItem[] {
  if (!Array.isArray(raw)) return [];
  return raw
    .filter(
      (m): m is HistoryItem =>
        !!m &&
        typeof m === "object" &&
        ((m as HistoryItem).role === "user" || (m as HistoryItem).role === "assistant") &&
        typeof (m as HistoryItem).content === "string" &&
        (m as HistoryItem).content.trim() !== ""
    )
    .slice(-12);
}

function sseErrorResponse(message: string): Response {
  const body = `data: ${JSON.stringify({ type: "error", error: message })}\n\n`;
  return new Response(body, { headers: SSE_HEADERS });
}

export async function POST(req: NextRequest) {
  // --- CopilotKit runtime v2 (AG-UI, single-route) -------------------------
  // Si le corps est une enveloppe CopilotKit {method, params, body}, on
  // délègue au CopilotRuntime v2 dont l'agent HttpAgent (@ag-ui/client)
  // pointe sur FastAPI /copilotkit/ag-ui. Le header Authorization de
  // l'utilisateur est relayé à l'agent (JWT -> outils Django).
  // Toute erreur ici ne touche pas le relais SSE/JSON ci-dessous.
  const probe = (await req.clone().json().catch(() => null)) as {
    method?: unknown;
  } | null;
  if (
    probe &&
    typeof probe === "object" &&
    typeof probe.method === "string" &&
    COPILOT_ENVELOPE_METHODS.has(probe.method)
  ) {
    try {
      const { CopilotRuntime, createCopilotRuntimeHandler } = await import(
        "@copilotkit/runtime/v2"
      );
      const { HttpAgent } = await import("@ag-ui/client");
      const runtime = new CopilotRuntime({
        agents: ({ request }: { request: Request }) => {
          const headers: Record<string, string> = {};
          const auth = request.headers.get("authorization");
          if (auth) headers["authorization"] = auth;
          return {
            default: new HttpAgent({ url: AG_UI_URL, headers }),
          };
        },
      });
      const handler = createCopilotRuntimeHandler({
        runtime,
        mode: "single-route",
        activateChannels: false,
      });
      return handler(req);
    } catch (e) {
      return NextResponse.json(
        {
          error: `Runtime CopilotKit indisponible : ${e instanceof Error ? e.message : String(e)}`,
        },
        { status: 502 }
      );
    }
  }

  const body = (await req.json().catch(() => ({}))) as {
    message?: string;
    stream?: boolean;
    history?: unknown;
  };
  const { message } = body;
  const history = cleanHistory(body.history);
  if (!message?.trim()) {
    return NextResponse.json({ reply: "Écrivez une question pour l'agent IA." }, { status: 400 });
  }

  // --- Streaming SSE -------------------------------------------------------
  if (body.stream === true) {
    const auth = req.headers.get("authorization") ?? "";
    // 1) Django (BFF, JWT requis) si le client a fourni un token.
    //    On relaie TOUJOURS la réponse de Django, erreurs comprises : retomber
    //    silencieusement sur FastAPI sans JWT ferait répondre l'agent avec ses
    //    données de démo en mémoire (autres chambres, autres prix) à la place
    //    des vraies données de l'hôtel.
    if (auth) {
      try {
        const djangoRes = await fetch(DJANGO_STREAM_URL, {
          method: "POST",
          headers: { "Content-Type": "application/json", Authorization: auth },
          body: JSON.stringify({ message, history }),
          signal: AbortSignal.timeout(120000),
        });
        if (djangoRes.ok && djangoRes.body) {
          return new Response(djangoRes.body, { headers: SSE_HEADERS });
        }
        if (djangoRes.status === 401) {
          return sseErrorResponse("Session expirée : reconnectez-vous pour utiliser l'agent.");
        }
        const data = await djangoRes.json().catch(() => ({}));
        const detail = typeof data.detail === "string" ? data.detail : null;
        return sseErrorResponse(detail ?? `Agent IA indisponible (Django ${djangoRes.status}).`);
      } catch {
        return sseErrorResponse(
          "Django ne répond pas (http://localhost:8000) : démarrez le backend Django, puis réessayez."
        );
      }
    }
    // 2) Sans token seulement : FastAPI direct (/agent/chat/stream), sans jwt
    //    (étape intermédiaire du TP, données de démo en mémoire).
    try {
      const fastapiRes = await fetch(AGENT_STREAM_URL, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message, history }),
        signal: AbortSignal.timeout(120000),
      });
      if (fastapiRes.ok && fastapiRes.body) {
        return new Response(fastapiRes.body, { headers: SSE_HEADERS });
      }
      const data = await fastapiRes.json().catch(() => ({}));
      const detail = typeof data.detail === "string" ? data.detail : null;
      return sseErrorResponse(
        detail ?? `Agent IA indisponible (backend ${fastapiRes.status}).`
      );
    } catch {
      return sseErrorResponse(
        "🤖 Agent IA indisponible pour le moment : le backend agent (http://localhost:8001/agent/chat/stream) ne répond pas. Démarrez le backend FastAPI/Django, puis réessayez."
      );
    }
  }

  // --- Non-streaming (comportement d'origine, inchangé) --------------------
  try {
    const res = await fetch(AGENT_URL, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message, history }),
      signal: AbortSignal.timeout(8000),
    });
    const data = await res.json().catch(() => ({}));
    // Relaye le message d'erreur clair du backend (ex. 503 : clé Groq manquante).
    if (!res.ok) {
      const detail = typeof data.detail === "string" ? data.detail : null;
      return NextResponse.json({
        reply: detail
          ? `🤖 Agent IA indisponible : ${detail}`
          : `Agent IA indisponible (backend ${res.status}).`,
        unavailable: true,
      });
    }
    const reply = data.reply ?? data.response ?? data.answer ?? data.message;
    if (typeof reply === "string" && reply.trim()) return NextResponse.json({ reply });
    return NextResponse.json({ reply: "Le backend agent a répondu sans message exploitable." });
  } catch {
    return NextResponse.json({
      reply:
        "🤖 Agent IA indisponible pour le moment : le backend agent (http://localhost:8001/copilotkit) ne répond pas. Démarrez le backend FastAPI/Django, puis réessayez. En attendant, je peux vous guider : essayez la page Chambres pour explorer les chambres, ou le Compteur pour tester le BFF.",
      unavailable: true,
    });
  }
}
