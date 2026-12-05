"use client";

import { useEffect, useState } from "react";
import { Loader2, Minus, Plus, RefreshCw } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

export default function CompteurPage() {
  const [value, setValue] = useState<number | null>(null);
  const [source, setSource] = useState<string>("");
  const [warning, setWarning] = useState<string>("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function load() {
    try {
      const res = await fetch("/api/counter", { cache: "no-store" });
      const data = await res.json();
      setValue(data.value);
      setSource(data.source ?? "");
      setWarning(data.warning ?? "");
      setError("");
    } catch {
      setError("Impossible de joindre /api/counter.");
    }
  }

  useEffect(() => { load(); }, []);

  async function change(action: "increment" | "decrement") {
    setBusy(true);
    setError("");
    try {
      const res = await fetch("/api/counter", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ action }),
      });
      const data = await res.json();
      setValue(data.value);
      setSource(data.source ?? "");
      setWarning(data.warning ?? "");
    } catch {
      setError("La mise à jour a échoué — réessayez.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <div className="animate-fade-up text-center">
        <h1 className="font-serif text-3xl font-semibold tracking-tight text-[#2B2620]">Compteur</h1>
        <p className="mt-2 text-[#8A7F70]">Compteur temps réel via le BFF Next.js → FastAPI <code className="rounded bg-[#F6EEDC] px-1.5 py-0.5 text-xs text-[#8C6D2F]">/api/counter</code></p>
      </div>

      <Card className="animate-fade-up overflow-hidden text-center" style={{ animationDelay: "100ms" }}>
        <div className="h-1.5 bg-gradient-to-r from-[#A8853F] via-[#C9A961] to-[#8C6D2F]" />
        <CardHeader>
          <CardTitle>Valeur actuelle</CardTitle>
          <CardDescription>
            Source : {source === "fastapi" ? "Backend FastAPI" : source === "local-fallback" ? "Fallback local (FastAPI absent)" : "…"}
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-6 pb-8">
          <p className="font-serif text-8xl font-semibold tabular-nums gradient-text">
            {value === null ? <Loader2 className="mx-auto h-16 w-16 animate-spin text-[#A8853F]" /> : value}
          </p>
          <div className="flex items-center justify-center gap-4">
            <Button size="lg" variant="outline" className="h-16 w-16 rounded-2xl text-2xl" onClick={() => change("decrement")} disabled={busy || value === null} aria-label="Décrémenter">
              <Minus className="h-7 w-7" />
            </Button>
            <Button size="lg" className="h-16 w-16 rounded-2xl text-2xl" onClick={() => change("increment")} disabled={busy || value === null} aria-label="Incrémenter">
              <Plus className="h-7 w-7" />
            </Button>
          </div>
          {busy && <p className="text-sm text-[#8A7F70]">Mise à jour…</p>}
          {error && <p className="text-sm text-[#B4552D]">{error}</p>}
          {warning && <Badge variant="warning" className="mx-auto">{warning}</Badge>}
          <div>
            <Button variant="ghost" size="sm" onClick={load}><RefreshCw className="h-3.5 w-3.5" /> Actualiser</Button>
          </div>
        </CardContent>
      </Card>

      <Card className="animate-fade-up" style={{ animationDelay: "180ms" }}>
        <CardContent className="p-5 text-sm leading-relaxed text-[#8A7F70]">
          <strong className="font-serif text-[#2B2620]">Comment ça marche :</strong> chaque clic appelle <code className="rounded bg-[#F6EEDC] px-1 px-0.5 text-xs text-[#8C6D2F]">POST /api/counter</code> (route handler Next.js),
          qui relaie vers <code className="rounded bg-[#F6EEDC] px-1 py-0.5 text-xs text-[#8C6D2F]">http://localhost:8001/counter</code> (FastAPI).
          Si FastAPI est arrêté, le BFF bascule sur un compteur local en mémoire : la page continue de fonctionner.
        </CardContent>
      </Card>
    </div>
  );
}
