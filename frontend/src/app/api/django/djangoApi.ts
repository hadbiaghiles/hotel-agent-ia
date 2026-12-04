// Helper BFF partagé : URL de Django + relais avec timeout 15 s.
export const DJANGO_API_URL = (process.env.DJANGO_API_URL ?? "http://localhost:8000").replace(/\/$/, "");

export async function relayToDjango(req: Request, path: string): Promise<Response> {
  const url = new URL(req.url);
  // Django (DRF) exige le slash final ; sans lui, Django répond 301 et
  // fetch perdrait le header Authorization sur la redirection cross-origin.
  const djangoPath = path.endsWith("/") ? path : `${path}/`;
  const target = `${DJANGO_API_URL}/api/${djangoPath}${url.search}`;
  const headers: Record<string, string> = {};
  const auth = req.headers.get("authorization");
  if (auth) headers["authorization"] = auth;
  const contentType = req.headers.get("content-type");
  if (contentType) headers["content-type"] = contentType;

  let body: string | undefined;
  if (req.method !== "GET" && req.method !== "HEAD") {
    body = await req.text().catch(() => undefined);
    if (body === "") body = undefined;
  }

  let res: Response;
  try {
    res = await fetch(target, {
      method: req.method,
      headers,
      body,
      signal: AbortSignal.timeout(15000),
    });
  } catch (err) {
    const isTimeout = err instanceof Error && err.name === "TimeoutError";
    return Response.json(
      { detail: isTimeout ? "Django ne répond pas (délai de 15 s dépassé)." : "Django indisponible." },
      { status: isTimeout ? 504 : 502 }
    );
  }
  // Relaie le statut Django et son corps (JSON ou texte brut).
  const text = await res.text();
  return new Response(text, {
    status: res.status,
    headers: { "content-type": res.headers.get("content-type") ?? "application/json" },
  });
}
