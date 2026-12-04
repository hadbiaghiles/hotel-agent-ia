import { NextRequest, NextResponse } from "next/server";

// BFF : relaie vers FastAPI http://localhost:8001/counter.
// Fallback local (en mémoire du processus Next.js) si FastAPI est absent :
// la page Compteur ne plante jamais.
let localValue = 0;
const BACKEND = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8001";

async function backend(op: "get" | "increment" | "decrement") {
  const url = `${BACKEND}/counter${op === "get" ? "" : `/${op}`}`;
  const res = await fetch(url, { method: op === "get" ? "GET" : "POST", cache: "no-store", signal: AbortSignal.timeout(2000) });
  if (!res.ok) throw new Error(`Backend ${res.status}`);
  return res.json();
}

export async function GET() {
  try {
    const data = await backend("get");
    const value = typeof data?.value === "number" ? data.value : typeof data?.count === "number" ? data.count : 0;
    localValue = value;
    return NextResponse.json({ value, source: "fastapi" });
  } catch {
    return NextResponse.json({ value: localValue, source: "local-fallback", warning: "Backend FastAPI indisponible (http://localhost:8001) — compteur local utilisé." });
  }
}

export async function POST(req: NextRequest) {
  const { action } = (await req.json().catch(() => ({}))) as { action?: string };
  const op = action === "decrement" ? "decrement" : "increment";
  try {
    const data = await backend(op);
    const value = typeof data?.value === "number" ? data.value : typeof data?.count === "number" ? data.count : localValue;
    localValue = value;
    return NextResponse.json({ value, source: "fastapi" });
  } catch {
    localValue += op === "increment" ? 1 : -1;
    return NextResponse.json({ value: localValue, source: "local-fallback", warning: "Backend FastAPI indisponible (http://localhost:8001) — compteur local utilisé." });
  }
}
