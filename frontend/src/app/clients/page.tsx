"use client";

import { useEffect, useMemo, useState } from "react";
import { Search, Users } from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { fetchClients, fetchReservations } from "@/lib/api";
import { formatDateFR, formatEUR, statsClient, type Client, type Reservation } from "@/lib/data";
import { isReader } from "@/lib/auth";

export default function ClientsPage() {
  const [clients, setClients] = useState<Client[]>([]);
  const [reservations, setReservations] = useState<Reservation[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [query, setQuery] = useState("");

  useEffect(() => {
    let alive = true;
    Promise.all([fetchClients(), fetchReservations()])
      .then(([cls, resas]) => { if (alive) { setClients(cls); setReservations(resas); } })
      .catch((e: Error) => { if (alive) setError(e.message); })
      .finally(() => { if (alive) setLoading(false); });
    return () => { alive = false; };
  }, []);

  const filtered = useMemo(
    () =>
      clients.filter(
        (c) =>
          query.trim() === "" ||
          c.nom.toLowerCase().includes(query.toLowerCase()) ||
          c.email.toLowerCase().includes(query.toLowerCase())
      ),
    [query, clients]
  );

  const reader = isReader();

  if (loading) return <p className="py-16 text-center text-slate-400">Chargement des clients…</p>;
  if (error) return <p className="py-16 text-center text-rose-300">Erreur : {error}</p>;

  return (
    <div className="space-y-6">
      <div className="animate-fade-up">
        <h1 className="text-3xl font-bold tracking-tight text-white">Clients</h1>
        <p className="mt-2 text-slate-400">{filtered.length} client(s) · {clients.length} au total — recherchez par nom ou email.</p>
        {reader && <p className="mt-1 text-xs text-amber-300">Compte Reader : lecture seule, aucune modification possible.</p>}
      </div>

      <Card className="animate-fade-up" style={{ animationDelay: "80ms" }}>
        <CardContent className="p-5">
          <div className="relative">
            <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
            <Input placeholder="Rechercher un client…" className="pl-10" value={query} onChange={(e) => setQuery(e.target.value)} />
          </div>
        </CardContent>
      </Card>

      <Card className="animate-fade-up" style={{ animationDelay: "160ms" }}>
        <CardHeader><CardTitle className="flex items-center gap-2"><Users className="h-5 w-5 text-violet-300" /> Liste des clients</CardTitle></CardHeader>
        <CardContent>
          {filtered.length === 0 ? (
            <p className="py-10 text-center text-slate-400">Aucun client ne correspond à votre recherche.</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-white/5 text-left text-xs uppercase tracking-wider text-slate-500">
                    <th className="pb-3 pr-4 font-medium">Client</th>
                    <th className="pb-3 pr-4 font-medium">Email</th>
                    <th className="pb-3 pr-4 font-medium">Téléphone</th>
                    <th className="pb-3 pr-4 font-medium">Séjours</th>
                    <th className="pb-3 pr-4 font-medium">Dépensé au total</th>
                    <th className="pb-3 font-medium">Dernière visite</th>
                  </tr>
                </thead>
                <tbody>
                  {filtered.map((c) => {
                    const stats = statsClient(c.id, reservations);
                    return (
                      <tr key={c.id} className="border-b border-white/5 last:border-0 hover:bg-white/[.02]">
                        <td className="py-3.5 pr-4">
                          <div className="flex items-center gap-3">
                            <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-sky-400 to-violet-500 text-sm font-bold text-white">
                              {c.nom.split(" ").map((p) => p[0]).join("")}
                            </span>
                            <span className="font-medium text-white">{c.nom}</span>
                          </div>
                        </td>
                        <td className="py-3.5 pr-4 text-slate-300">{c.email}</td>
                        <td className="py-3.5 pr-4 tabular-nums text-slate-400">{c.telephone || "—"}</td>
                        <td className="py-3.5 pr-4 tabular-nums text-slate-300">{stats.sejours}</td>
                        <td className="py-3.5 pr-4 font-semibold tabular-nums text-white">{formatEUR(stats.depenseTotale)}</td>
                        <td className="py-3.5 text-slate-400">{stats.derniereVisite ? formatDateFR(stats.derniereVisite) : "—"}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
