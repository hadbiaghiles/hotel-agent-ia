"use client";

import { useEffect, useMemo, useState } from "react";
import { Filter, Search, Users } from "lucide-react";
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

  if (loading) return <p className="py-16 text-center text-[#8A7F70]">Chargement des chambres…</p>;
  if (error) return <p className="py-16 text-center text-[#B4552D]">Erreur : {error}</p>;

  return (
    <div className="space-y-6">
      <div className="animate-fade-up">
        <h1 className="font-serif text-3xl font-semibold tracking-tight text-[#2B2620]">Chambres</h1>
        <p className="mt-2 text-[#8A7F70]">{filtered.length} chambre(s) · {chambres.length} au total, dont {libres} libre(s) — recherchez, filtrez, explorez.</p>
        {reader && <p className="mt-1 text-xs text-[#8C6D2F]">Compte Reader : lecture seule, aucune modification possible.</p>}
      </div>

      <Card className="animate-fade-up" style={{ animationDelay: "80ms" }}>
        <CardContent className="flex flex-col gap-4 p-5 lg:flex-row lg:items-center">
          <div className="relative flex-1">
            <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[#8A7F70]" />
            <Input placeholder="Rechercher par numéro ou type de chambre…" className="pl-10" value={query} onChange={(e) => setQuery(e.target.value)} />
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Filter className="h-4 w-4 text-[#8A7F70]" />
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
        <p className="py-10 text-center text-[#8A7F70]">Aucune chambre ne correspond à votre recherche.</p>
      ) : (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
          {filtered.map((c, i) => (
            <Card key={c.numero} className="animate-fade-up overflow-hidden" style={{ animationDelay: `${120 + i * 40}ms` }}>
              {c.photo_url ? (
                <div className="relative h-44 w-full overflow-hidden">
                  <img src={c.photo_url} alt={`Chambre ${c.numero} — ${c.type}`} className="h-full w-full object-cover transition-transform duration-500 hover:scale-105" loading="lazy" />
                </div>
              ) : null}
              <CardHeader className="flex flex-row items-start justify-end space-y-0 pb-2">
                <Badge variant={STATUS_VARIANT[c.statut]}>{STATUT_CHAMBRE_LABEL[c.statut]}</Badge>
              </CardHeader>
              <CardContent>
                <CardTitle className="font-serif text-2xl">Chambre {c.numero}</CardTitle>
                <p className="mt-0.5 text-sm uppercase tracking-[0.14em] text-[#A89B87]">{c.type} · Étage {etage(c.numero)}</p>
                <p className="mt-3 text-sm leading-relaxed text-[#6B6156]">Chambre {c.type} pour {c.capacite} personne(s), {formatEUR(toNumber(c.prix_nuit))} la nuit.</p>
                <div className="mt-4 flex items-end justify-between border-t border-[#EFE6CF] pt-4">
                  <span className="flex items-center gap-1.5 text-sm text-[#8A7F70]"><Users className="h-4 w-4" /> {c.capacite} pers.</span>
                  <span className="font-serif text-2xl font-semibold text-[#2B2620]">{formatEUR(toNumber(c.prix_nuit))} <span className="font-sans text-xs font-normal text-[#8A7F70]">/ nuit</span></span>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
