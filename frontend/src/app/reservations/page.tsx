"use client";

import { useEffect, useMemo, useState } from "react";
import { CalendarCheck, Filter, Search } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { fetchChambres, fetchReservations, fetchServices } from "@/lib/api";
import { STATUT_RESERVATION_LABEL, formatDateFR, formatEUR, toNumber, type Reservation, type StatutReservationDjango } from "@/lib/data";
import { isReader } from "@/lib/auth";

const STATUS_VARIANT: Record<StatutReservationDjango, "success" | "info" | "danger"> = {
  confirmee: "info",
  terminee: "success",
  annulee: "danger",
};

const STATUTS: ("Tous" | StatutReservationDjango)[] = ["Tous", "confirmee", "terminee", "annulee"];

export default function ReservationsPage() {
  const [reservations, setReservations] = useState<Reservation[]>([]);
  const [typeParChambre, setTypeParChambre] = useState<Record<string, string>>({});
  const [servicesParResa, setServicesParResa] = useState<Record<number, string[]>>({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [query, setQuery] = useState("");
  const [statut, setStatut] = useState<"Tous" | StatutReservationDjango>("Tous");

  useEffect(() => {
    let alive = true;
    Promise.all([fetchReservations(), fetchChambres(), fetchServices()])
      .then(([resas, chambres, services]) => {
        if (!alive) return;
        setReservations(resas);
        setTypeParChambre(Object.fromEntries(chambres.map((c) => [c.numero, c.type])));
        const parResa: Record<number, string[]> = {};
        for (const s of services) {
          if (s.reservation != null) (parResa[s.reservation] ??= []).push(s.nom);
        }
        setServicesParResa(parResa);
      })
      .catch((e: Error) => { if (alive) setError(e.message); })
      .finally(() => { if (alive) setLoading(false); });
    return () => { alive = false; };
  }, []);

  const filtered = useMemo(
    () =>
      reservations.filter(
        (r) =>
          (statut === "Tous" || r.statut === statut) &&
          (query.trim() === "" ||
            r.client_nom.toLowerCase().includes(query.toLowerCase()) ||
            String(r.id).includes(query.trim()) ||
            r.chambre_numero.includes(query.trim()))
      ).sort((a, b) => (a.date_arrivee < b.date_arrivee ? 1 : -1)),
    [query, statut, reservations]
  );

  const totalFiltre = filtered.reduce((s, r) => s + (r.statut === "annulee" ? 0 : toNumber(r.total)), 0);
  const reader = isReader();

  if (loading) return <p className="py-16 text-center text-[#8A7F70]">Chargement des réservations…</p>;
  if (error) return <p className="py-16 text-center text-[#B4552D]">Erreur : {error}</p>;

  return (
    <div className="space-y-6">
      <div className="animate-fade-up">
        <h1 className="font-serif text-3xl font-semibold tracking-tight text-[#2B2620]">Réservations</h1>
        <p className="mt-2 text-[#8A7F70]">{filtered.length} réservation(s) · {reservations.length} au total — total filtré (hors annulées) : {formatEUR(totalFiltre)}.</p>
        {reader && <p className="mt-1 text-xs text-[#8C6D2F]">Compte Reader : lecture seule, aucune modification possible.</p>}
      </div>

      <Card className="animate-fade-up" style={{ animationDelay: "80ms" }}>
        <CardContent className="flex flex-col gap-4 p-5 lg:flex-row lg:items-center">
          <div className="relative flex-1">
            <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[#8A7F70]" />
            <Input placeholder="Rechercher par client, référence ou chambre…" className="pl-10" value={query} onChange={(e) => setQuery(e.target.value)} />
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Filter className="h-4 w-4 text-[#8A7F70]" />
            {STATUTS.map((s) => (
              <Button key={s} size="sm" variant={statut === s ? "default" : "outline"} onClick={() => setStatut(s)}>
                {s === "Tous" ? "Tous" : STATUT_RESERVATION_LABEL[s]}
              </Button>
            ))}
          </div>
        </CardContent>
      </Card>

      <Card className="animate-fade-up" style={{ animationDelay: "160ms" }}>
        <CardHeader><CardTitle className="flex items-center gap-2"><CalendarCheck className="h-5 w-5 text-[#A8853F]" /> Tableau des réservations</CardTitle></CardHeader>
        <CardContent>
          {filtered.length === 0 ? (
            <p className="py-10 text-center text-[#8A7F70]">Aucune réservation ne correspond à votre recherche.</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-[#EFE6CF] text-left text-xs uppercase tracking-wider text-[#8A7F70]">
                    <th className="pb-3 pr-4 font-medium">Réf.</th>
                    <th className="pb-3 pr-4 font-medium">Client</th>
                    <th className="pb-3 pr-4 font-medium">Chambre</th>
                    <th className="pb-3 pr-4 font-medium">Arrivée</th>
                    <th className="pb-3 pr-4 font-medium">Départ</th>
                    <th className="pb-3 pr-4 font-medium">Nuits</th>
                    <th className="pb-3 pr-4 font-medium">Services</th>
                    <th className="pb-3 pr-4 font-medium">Total</th>
                    <th className="pb-3 font-medium">Statut</th>
                  </tr>
                </thead>
                <tbody>
                  {filtered.map((r) => (
                    <tr key={r.id} className="border-b border-[#EFE6CF] last:border-0 hover:bg-[#F6EEDC]/50">
                      <td className="py-3.5 pr-4 font-mono text-xs text-[#8A7F70]">#{r.id}</td>
                      <td className="py-3.5 pr-4 font-medium text-[#2B2620]">{r.client_nom}</td>
                      <td className="py-3.5 pr-4 text-[#6B6156]">{r.chambre_numero}{typeParChambre[r.chambre_numero] ? ` · ${typeParChambre[r.chambre_numero]}` : ""}</td>
                      <td className="py-3.5 pr-4 text-[#8A7F70]">{formatDateFR(r.date_arrivee)}</td>
                      <td className="py-3.5 pr-4 text-[#8A7F70]">{formatDateFR(r.date_depart)}</td>
                      <td className="py-3.5 pr-4 tabular-nums text-[#6B6156]">{r.nb_nuits}</td>
                      <td className="py-3.5 pr-4 text-[#8A7F70]">{(servicesParResa[r.id] ?? []).length > 0 ? servicesParResa[r.id].join(", ") : "—"}</td>
                      <td className="py-3.5 pr-4 font-semibold tabular-nums text-[#2B2620]">{formatEUR(toNumber(r.total))}</td>
                      <td className="py-3.5"><Badge variant={STATUS_VARIANT[r.statut]}>{STATUT_RESERVATION_LABEL[r.statut]}</Badge></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
