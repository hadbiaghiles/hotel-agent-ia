"use client";

import { useEffect, useMemo, useState } from "react";
import { BedDouble, Filter, Search, Users } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { fetchChambres } from "@/lib/api";
import { STATUT_CHAMBRE_LABEL, formatEUR, toNumber, type Chambre, type StatutChambreDjango, type TypeChambre } from "@/lib/data";
import { isReader } from "@/lib/auth";

const STATUS_VARIANT: Record<StatutChambreDjango, "success" | "info" | "warning"> = {
  libre: "success",
  occupee: "info",
  maintenance: "warning",
};

const TYPES: ("Tous" | TypeChambre)[] = ["Tous", "Standard", "Deluxe", "Suite", "Familiale"];
const STATUTS: ("Tous" | StatutChambreDjango)[] = ["Tous", "libre", "occupee", "maintenance"];

function etage(numero: string): string {
  const n = parseInt(numero, 10);
  return Number.isNaN(n) ? "—" : String(Math.floor(n / 100));
}

export default function ChambresPage() {
  const [chambres, setChambres] = useState<Chambre[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [query, setQuery] = useState("");
  const [type, setType] = useState<"Tous" | TypeChambre>("Tous");
  const [statut, setStatut] = useState<"Tous" | StatutChambreDjango>("Tous");

  useEffect(() => {
    let alive = true;
    fetchChambres()
      .then((data) => { if (alive) setChambres(data); })
      .catch((e: Error) => { if (alive) setError(e.message); })
      .finally(() => { if (alive) setLoading(false); });
    return () => { alive = false; };
  }, []);

  const filtered = useMemo(
    () =>
      chambres.filter(
        (c) =>
          (type === "Tous" || c.type === type) &&
          (statut === "Tous" || c.statut === statut) &&
          (query.trim() === "" ||
            c.numero.includes(query.trim()) ||
            c.type.toLowerCase().includes(query.toLowerCase()))
      ),
    [query, type, statut, chambres]
  );

  const libres = chambres.filter((c) => c.statut === "libre").length;
  const reader = isReader();

  if (loading) return <p className="py-16 text-center text-slate-400">Chargement des chambres…</p>;
  if (error) return <p className="py-16 text-center text-rose-300">Erreur : {error}</p>;

  return (
    <div className="space-y-6">
      <div className="animate-fade-up">
        <h1 className="text-3xl font-bold tracking-tight text-white">Chambres</h1>
        <p className="mt-2 text-slate-400">{filtered.length} chambre(s) · {chambres.length} au total, dont {libres} libre(s) — recherchez, filtrez, explorez.</p>
        {reader && <p className="mt-1 text-xs text-amber-300">Compte Reader : lecture seule, aucune modification possible.</p>}
      </div>

      <Card className="animate-fade-up" style={{ animationDelay: "80ms" }}>
        <CardContent className="flex flex-col gap-4 p-5 lg:flex-row lg:items-center">
          <div className="relative flex-1">
            <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
            <Input placeholder="Rechercher par numéro ou type de chambre…" className="pl-10" value={query} onChange={(e) => setQuery(e.target.value)} />
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Filter className="h-4 w-4 text-slate-500" />
            {TYPES.map((t) => (
              <Button key={t} size="sm" variant={type === t ? "default" : "outline"} onClick={() => setType(t)}>{t}</Button>
            ))}
          </div>
        </CardContent>
        <CardContent className="flex flex-wrap gap-2 pt-0">
          {STATUTS.map((s) => (
            <Button key={s} size="sm" variant={statut === s ? "secondary" : "ghost"} onClick={() => setStatut(s)}>
              {s === "Tous" ? "Tous" : STATUT_CHAMBRE_LABEL[s]}
            </Button>
          ))}
        </CardContent>
      </Card>

      {filtered.length === 0 ? (
        <p className="py-10 text-center text-slate-400">Aucune chambre ne correspond à votre recherche.</p>
      ) : (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
          {filtered.map((c, i) => (
            <Card key={c.numero} className="animate-fade-up overflow-hidden" style={{ animationDelay: `${120 + i * 40}ms` }}>
              <CardHeader className="flex flex-row items-start justify-between space-y-0 pb-2">
                <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-gradient-to-br from-violet-500 to-fuchsia-500 shadow-lg">
                  <BedDouble className="h-5 w-5 text-white" />
                </div>
                <Badge variant={STATUS_VARIANT[c.statut]}>{STATUT_CHAMBRE_LABEL[c.statut]}</Badge>
              </CardHeader>
              <CardContent>
                <CardTitle className="text-xl">Chambre {c.numero}</CardTitle>
                <p className="mt-0.5 text-sm text-slate-400">{c.type} · Étage {etage(c.numero)}</p>
                <p className="mt-3 text-sm leading-relaxed text-slate-300">Chambre {c.type} pour {c.capacite} personne(s), {formatEUR(toNumber(c.prix_nuit))} la nuit.</p>
                <div className="mt-4 flex items-end justify-between border-t border-white/5 pt-4">
                  <span className="flex items-center gap-1.5 text-sm text-slate-400"><Users className="h-4 w-4" /> {c.capacite} pers.</span>
                  <span className="text-lg font-bold text-white">{formatEUR(toNumber(c.prix_nuit))} <span className="text-xs font-normal text-slate-500">/ nuit</span></span>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
