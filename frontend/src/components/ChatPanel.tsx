"use client";

import { useRef, useState } from "react";
import { Bot, Loader2, Send, Sparkles } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { displayName, useAuth } from "@/lib/useAuth";

interface Msg { role: "user" | "assistant"; content: string }

// Uniquement des demandes que l'agent sait traiter avec ses outils
// (disponibilités, chambres, réservations, clients, création, annulation, mail).
const SUGGESTIONS = [
  "Quelles chambres sont libres du 12 au 15 décembre ?",
  "Liste les réservations confirmées",
  "Prépare le mail de confirmation de la réservation 1",
  "Quels sont les clients de l'hôtel ?",
];

/** Nombre max de messages précédents renvoyés à l'agent (le salut initial n'en fait pas partie). */
const MAX_HISTORY = 12;

/**
 * Panneau de chat élégant « Agent IA ».
 * Il appelle /api/copilotkit (BFF) en streaming SSE ({"stream": true}) :
 * les tokens s'affichent au fur et à mesure via ReadableStream. Le BFF
 * relaie vers Django /api/agent/chat/stream/ (JWT localStorage "hotel_jwt")
 * ou vers FastAPI /agent/chat/stream directement.
 * CopilotKit (react-core / react-ui / runtime) est installé comme dépendance ;
 * ce panneau est le fallback gracieux tant que le runtime CopilotKit n'est pas
 * branché à un backend agent compatible AG-UI (voir README ai-service).
 */
export function ChatPanel({ compact = false }: { compact?: boolean }) {
  const { username } = useAuth();
  const [messages, setMessages] = useState<Msg[]>([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const endRef = useRef<HTMLDivElement>(null);

  /** Lit un flux SSE et appelle onEvent pour chaque objet JSON `data: {...}`. */
  async function readSse(res: Response, onEvent: (ev: { type?: string; text?: string; response?: string; error?: string; name?: string; result?: string }) => void) {
    const reader = res.body?.getReader();
    if (!reader) return;
    const decoder = new TextDecoder();
    let buffer = "";
    try {
      for (;;) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        let idx: number;
        while ((idx = buffer.indexOf("\n\n")) !== -1) {
          const rawEvent = buffer.slice(0, idx);
          buffer = buffer.slice(idx + 2);
          for (const line of rawEvent.split("\n")) {
            if (!line.startsWith("data:")) continue;
            try {
              onEvent(JSON.parse(line.slice(5).trim()));
            } catch {
              // Ligne non-JSON : ignorée.
            }
          }
        }
      }
    } finally {
      reader.releaseLock();
    }
  }

  async function send(text?: string) {
    const content = (text ?? input).trim();
    if (!content || loading) return;
    setInput("");
    // Historique = échanges précédents (sans réponses vides/en erreur), pour
    // que l'agent garde le fil : « et pour la 202 ? », « oui, confirme ».
    const history = messages
      .filter((m) => m.content.trim() !== "" && !m.content.startsWith("⚠️"))
      .slice(-MAX_HISTORY)
      .map((m) => ({ role: m.role, content: m.content }));
    setMessages((m) => [...m, { role: "user", content }, { role: "assistant", content: "" }]);
    setLoading(true);
    const updateAssistant = (fn: (prev: string) => string) =>
      setMessages((m) => {
        const next = [...m];
        const last = next[next.length - 1];
        if (last && last.role === "assistant") next[next.length - 1] = { ...last, content: fn(last.content) };
        return next;
      });
    try {
      // JWT stocké après login (clé "hotel_jwt", chantier 3) : transmis au
      // BFF qui le relaie à Django. Absent = BFF appelle FastAPI sans jwt.
      const jwt = typeof window !== "undefined" ? localStorage.getItem("hotel_jwt") : null;
      const res = await fetch("/api/copilotkit", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          ...(jwt ? { Authorization: `Bearer ${jwt}` } : {}),
        },
        body: JSON.stringify({ message: content, history, stream: true }),
      });
      const contentType = res.headers.get("content-type") ?? "";
      if (contentType.includes("text/event-stream") && res.body) {
        // Streaming : les tokens s'affichent au fur et à mesure.
        let gotToken = false;
        await readSse(res, (ev) => {
          if (ev.type === "token" && typeof ev.text === "string") {
            gotToken = true;
            updateAssistant((prev) => prev + ev.text);
          } else if (ev.type === "done" && typeof ev.response === "string" && ev.response) {
            const finalText = ev.response;
            updateAssistant(() => finalText);
          } else if (ev.type === "error") {
            updateAssistant((prev) => prev || `⚠️ ${ev.error ?? "Erreur de l'agent IA."}`);
          }
        });
        if (!gotToken) {
          updateAssistant((prev) => prev || "Réponse vide du backend.");
        }
      } else {
        // Fallback non-streaming (JSON) si le BFF répond en JSON.
        const data = await res.json().catch(() => ({}));
        updateAssistant(() => data.reply ?? data.response ?? data.message ?? "Réponse vide du backend.");
      }
    } catch {
      updateAssistant((prev) => prev || "⚠️ Impossible de joindre l'agent IA pour le moment. Vérifiez que le backend est démarré (port 8001), puis réessayez.");
    } finally {
      setLoading(false);
      setTimeout(() => endRef.current?.scrollIntoView({ behavior: "smooth" }), 50);
    }
  }

  return (
    <div className={`flex flex-col overflow-hidden rounded-2xl border border-white/10 bg-white/[.03] ${compact ? "h-[520px]" : "h-[calc(100vh-220px)] min-h-[520px]"}`}>
      <div className="flex items-center gap-3 border-b border-white/5 bg-gradient-to-r from-violet-600/20 to-transparent px-5 py-4">
        <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-violet-600 shadow-lg shadow-violet-600/30">
          <Bot className="h-5 w-5 text-white" />
        </div>
        <div>
          <p className="font-semibold text-white">Agent IA — HôtelIA</p>
          <p className="flex items-center gap-1.5 text-xs text-emerald-300">
            <span className="h-1.5 w-1.5 rounded-full bg-emerald-400 animate-pulse-dot" /> Connecté à l'API de l'hôtel
          </p>
        </div>
        <Sparkles className="ml-auto h-4 w-4 text-violet-300" />
      </div>

      <div className="flex-1 space-y-4 overflow-y-auto p-5">
        <div className="flex justify-start">
          <div className="max-w-[80%] rounded-2xl rounded-bl-md border border-white/10 bg-white/5 px-4 py-3 text-sm leading-relaxed text-slate-200">
            Bonjour{username ? ` ${displayName(username)}` : ""} 👋 Je suis l&apos;agent IA d&apos;HôtelIA. Demandez-moi les chambres libres sur des dates, une réservation à créer ou à annuler, ou un mail de confirmation — je consulte les vraies données de l&apos;hôtel.
          </div>
        </div>
        {messages.map((m, i) => (
          <div key={i} className={`flex ${m.role === "user" ? "justify-end" : "justify-start"}`}>
            <div className={`max-w-[80%] rounded-2xl px-4 py-3 text-sm leading-relaxed animate-fade-in ${m.role === "user" ? "rounded-br-md bg-violet-600 text-white shadow-lg shadow-violet-600/25" : "rounded-bl-md border border-white/10 bg-white/5 text-slate-200"}`}>
              {m.content}
            </div>
          </div>
        ))}
        {loading && (
          <div className="flex items-center gap-2 text-sm text-slate-400">
            <Loader2 className="h-4 w-4 animate-spin" /> L&apos;agent réfléchit…
          </div>
        )}
        <div ref={endRef} />
      </div>

      <div className="space-y-3 border-t border-white/5 p-4">
        <div className="flex flex-wrap gap-2">
          {SUGGESTIONS.map((s) => (
            <button key={s} onClick={() => send(s)} className="rounded-full border border-white/10 bg-white/5 px-3 py-1.5 text-xs text-slate-300 transition hover:border-violet-500/40 hover:text-white">
              {s}
            </button>
          ))}
        </div>
        <form
          className="flex gap-2"
          onSubmit={(e) => { e.preventDefault(); send(); }}
        >
          <Input value={input} onChange={(e) => setInput(e.target.value)} placeholder="Écrivez votre question…" className="flex-1" />
          <Button type="submit" disabled={loading || !input.trim()} aria-label="Envoyer">
            <Send className="h-4 w-4" />
          </Button>
        </form>
      </div>
    </div>
  );
}
