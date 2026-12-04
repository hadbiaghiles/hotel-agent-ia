"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowRight, ArrowUpRight, BedDouble, CalendarCheck, DoorOpen, Euro, LogOut, TrendingUp } from "lucide-react";
import { Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { fetchChambres, fetchReservations } from "@/lib/api";
import { logout } from "@/lib/auth";
import { displayName, useAuth } from "@/lib/useAuth";
import {
  STATUT_RESERVATION_LABEL,
  aujourdhuiISO,
  chambresLibres,
  dernieresReservations,
  formatDateFR,
  formatEUR,
  reservationsEnCours,
  revenusParMois,
  revenusParType,
  revenusTotaux,
  statutsReservations,
  tauxOccupation,
  toNumber,
  type Chambre,
  type Reservation,
} from "@/lib/data";
import { ChatPanel } from "@/components/ChatPanel";

const PIE_COLORS = ["#8b5cf6", "#34d399", "#fb7185"];
const PIE_STATUT: Record<string, string> = { "Confirmée": "#8b5cf6", "Terminée": "#34d399", "Annulée": "#fb7185" };

function useCountUp(target: number, duration = 1200) {
  const [value, setValue] = useState(0);
  useEffect(() => {
    let raf = 0;
    const start = performance.now();
    const tick = (now: number) => {
      const p = Math.min(1, (now - start) / duration);
      setValue(Math.round(target * (1 - Math.pow(1 - p, 3))));
      if (p < 1) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [target, duration]);
  return value;
}

function Kpi({ icon: Icon, label, value, suffix, delta, gradient, delay }: { icon: typeof BedDouble; label: string; value: number; suffix?: string; delta: string; gradient: string; delay: number }) {
  const v = useCountUp(value);
  return (
    <Card className="animate-fade-up overflow-hidden" style={{ animationDelay: `${delay}ms` }}>
      <CardContent className="p-5">
        <div className="flex items-start justify-between">
          <div className={`flex h-11 w-11 items-center justify-center rounded-xl bg-gradient-to-br ${gradient} shadow-lg`}>
            <Icon className="h-5 w-5 text-white" />
          </div>
          <Badge variant="success" className="gap-1"><TrendingUp className="h-3 w-3" />{delta}</Badge>
        </div>
        <p className="mt-4 text-3xl font-bold tabular-nums text-white">{v.toLocaleString("fr-FR")}{suffix ?? ""}</p>
        <p className="mt-1 text-sm text-slate-400">{label}</p>
      </CardContent>
    </Card>
  );
}

const tooltipStyle = { background: "#0f172a", border: "1px solid rgba(255,255,255,.1)", borderRadius: 12, color: "#fff", fontSize: 13 };

export default function Dashboard() {
  const router = useRouter();
  const { username, role } = useAuth();
  const [chambres, setChambres] = useState<Chambre[]>([]);
  const [reservations, setReservations] = useState<Reservation[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let alive = true;
    Promise.all([fetchChambres(), fetchReservations()])
      .then(([chs, resas]) => { if (alive) { setChambres(chs); setReservations(resas); } })
      .catch((e: Error) => { if (alive) setError(e.message); })
      .finally(() => { if (alive) setLoading(false); });
    return () => { alive = false; };
  }, []);

  if (loading) return <p className="py-16 text-center text-slate-400">Chargement du tableau de bord…</p>;
  if (error) return <p className="py-16 text-center text-rose-300">Erreur : {error}</p>;

  const aujourdhui = aujourdhuiISO();
  const occupation = tauxOccupation(chambres);
  const occupees = chambres.filter((c) => c.statut === "occupee").length;
  const revenus = revenusTotaux(reservations);
  const enCours = reservationsEnCours(reservations, aujourdhui);
  const libres = chambresLibres(chambres);
  const statuts = statutsReservations(reservations);
  const revenusType = revenusParType(chambres, reservations);
  const revenusMois = revenusParMois(reservations, 2026);
  const dernieres = dernieresReservations(reservations, 5);
  // Dernières réservations créées (par date de création Django).
  const dernieresCreees = [...reservations]
    .sort((a, b) => (a.cree_le < b.cree_le ? 1 : -1))
    .slice(0, 5);

  return (
    <div className="space-y-6">
      <div className="animate-fade-up flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold tracking-tight text-white sm:text-4xl">
            Bonjour, {displayName(username)} <span className="gradient-text">👋</span>
          </h1>
          <p className="mt-2 text-slate-400">Voici l&apos;état de votre hôtel aujourd&apos;hui — <span className="text-slate-200">{formatDateFR(aujourdhui)}</span>{role ? <> · <span className="text-slate-200">{role}</span></> : null}.</p>
        </div>
        <div className="flex items-center gap-2">
          <Button variant="outline" size="sm" onClick={() => { logout(); router.push("/login"); }}>
            <LogOut className="h-4 w-4" /> Se déconnecter
          </Button>
          <Link href="/chambres" className="inline-flex items-center gap-2 rounded-xl bg-violet-600 px-4 py-2.5 text-sm font-semibold text-white shadow-lg shadow-violet-600/25 transition hover:bg-violet-500">
            <BedDouble className="h-4 w-4" /> Voir les chambres <ArrowRight className="h-4 w-4" />
          </Link>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <Kpi icon={BedDouble} label="Taux d'occupation" value={occupation} suffix=" %" delta={`${occupees} occupée(s) / ${chambres.length}`} gradient="from-violet-500 to-fuchsia-500" delay={0} />
        <Kpi icon={Euro} label="Revenus totaux" value={revenus} suffix=" €" delta="hors annulées" gradient="from-sky-500 to-cyan-400" delay={80} />
        <Kpi icon={CalendarCheck} label="Réservations en cours" value={enCours.length} delta="aujourd'hui" gradient="from-emerald-500 to-teal-400" delay={160} />
        <Kpi icon={DoorOpen} label="Chambres libres" value={libres.length} delta={`sur ${chambres.length} chambres`} gradient="from-amber-500 to-orange-400" delay={240} />
      </div>

      <div className="grid grid-cols-1 gap-4 xl:grid-cols-3">
        <Card className="animate-fade-up xl:col-span-2" style={{ animationDelay: "200ms" }}>
          <CardHeader>
            <CardTitle>Revenus par mois (2026)</CardTitle>
            <CardDescription>Revenus des réservations non annulées, par mois d&apos;arrivée — données Django</CardDescription>
          </CardHeader>
          <CardContent>
            <div className="h-[280px] w-full">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={revenusMois} margin={{ top: 5, right: 10, left: -10, bottom: 0 }}>
                  <defs>
                    <linearGradient id="gRevenus" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stopColor="#38bdf8" stopOpacity={0.6} />
                      <stop offset="100%" stopColor="#38bdf8" stopOpacity={0} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,.06)" vertical={false} />
                  <XAxis dataKey="mois" stroke="#64748b" fontSize={12} tickLine={false} axisLine={false} />
                  <YAxis stroke="#64748b" fontSize={12} tickLine={false} axisLine={false} />
                  <Tooltip contentStyle={tooltipStyle} formatter={(v: number | string) => formatEUR(Number(v))} />
                  <Area type="monotone" dataKey="revenus" stroke="#38bdf8" strokeWidth={2.5} fill="url(#gRevenus)" name="Revenus" />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          </CardContent>
        </Card>

        <Card className="animate-fade-up" style={{ animationDelay: "280ms" }}>
          <CardHeader>
            <CardTitle>Statuts des réservations</CardTitle>
            <CardDescription>Répartition des {reservations.length} réservations</CardDescription>
          </CardHeader>
          <CardContent>
            <div className="h-[200px] w-full">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie data={statuts} dataKey="value" nameKey="name" innerRadius={55} outerRadius={85} paddingAngle={3} stroke="none">
                    {statuts.map((s) => <Cell key={s.name} fill={PIE_STATUT[s.name] ?? PIE_COLORS[0]} />)}
                  </Pie>
                  <Tooltip contentStyle={tooltipStyle} />
                </PieChart>
              </ResponsiveContainer>
            </div>
            <ul className="mt-2 space-y-2">
              {statuts.map((d) => (
                <li key={d.name} className="flex items-center gap-2 text-sm">
                  <span className="h-2.5 w-2.5 rounded-full" style={{ background: PIE_STATUT[d.name] ?? PIE_COLORS[0] }} />
                  <span className="text-slate-300">{d.name}</span>
                  <span className="ml-auto font-semibold text-white">{d.value}</span>
                </li>
              ))}
            </ul>
          </CardContent>
        </Card>
      </div>

      <div className="grid grid-cols-1 gap-4 xl:grid-cols-3">
        <Card className="animate-fade-up" style={{ animationDelay: "320ms" }}>
          <CardHeader>
            <CardTitle>Revenus par type de chambre</CardTitle>
            <CardDescription>Total des réservations non annulées</CardDescription>
          </CardHeader>
          <CardContent>
            <div className="h-[260px] w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={revenusType} layout="vertical" margin={{ top: 0, right: 10, left: 0, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,.06)" horizontal={false} />
                  <XAxis type="number" stroke="#64748b" fontSize={12} tickLine={false} axisLine={false} tickFormatter={(v: number) => `${v} €`} />
                  <YAxis type="category" dataKey="type" stroke="#cbd5e1" fontSize={12} width={80} tickLine={false} axisLine={false} />
                  <Tooltip contentStyle={tooltipStyle} formatter={(v: number | string) => formatEUR(Number(v))} />
                  <Bar dataKey="revenus" fill="#8b5cf6" radius={[0, 8, 8, 0]} barSize={22} name="Revenus" />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </CardContent>
        </Card>

        <Card className="animate-fade-up xl:col-span-2" style={{ animationDelay: "360ms" }}>
          <CardHeader className="flex flex-row items-center justify-between space-y-0">
            <div><CardTitle>Dernières réservations</CardTitle><CardDescription>Les 5 réservations les plus récentes (par date d&apos;arrivée)</CardDescription></div>
            <Link href="/reservations" className="text-sm font-medium text-violet-300 hover:text-violet-200">Tout voir <ArrowUpRight className="inline h-4 w-4" /></Link>
          </CardHeader>
          <CardContent>
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-white/5 text-left text-xs uppercase tracking-wider text-slate-500">
                    <th className="pb-3 pr-4 font-medium">Réf.</th>
                    <th className="pb-3 pr-4 font-medium">Client</th>
                    <th className="pb-3 pr-4 font-medium">Chambre</th>
                    <th className="pb-3 pr-4 font-medium">Arrivée</th>
                    <th className="pb-3 pr-4 font-medium">Départ</th>
                    <th className="pb-3 pr-4 font-medium">Total</th>
                    <th className="pb-3 font-medium">Statut</th>
                  </tr>
                </thead>
                <tbody>
                  {dernieres.map((r) => (
                    <tr key={r.id} className="border-b border-white/5 last:border-0 hover:bg-white/[.02]">
                      <td className="py-3 pr-4 font-mono text-xs text-slate-400">#{r.id}</td>
                      <td className="py-3 pr-4 font-medium text-white">{r.client_nom}</td>
                      <td className="py-3 pr-4 text-slate-300">{r.chambre_numero}</td>
                      <td className="py-3 pr-4 text-slate-400">{formatDateFR(r.date_arrivee)}</td>
                      <td className="py-3 pr-4 text-slate-400">{formatDateFR(r.date_depart)}</td>
                      <td className="py-3 pr-4 font-semibold tabular-nums text-white">{formatEUR(toNumber(r.total))}</td>
                      <td className="py-3"><Badge variant={r.statut === "annulee" ? "danger" : r.statut === "terminee" ? "success" : "info"}>{STATUT_RESERVATION_LABEL[r.statut]}</Badge></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </CardContent>
        </Card>
      </div>

      <div className="grid grid-cols-1 gap-4 xl:grid-cols-3">
        <Card className="animate-fade-up xl:col-span-1" style={{ animationDelay: "400ms" }}>
          <CardHeader><CardTitle>Dernières réservations créées</CardTitle><CardDescription>Les 5 plus récentes créations (Django)</CardDescription></CardHeader>
          <CardContent>
            <ul className="space-y-4">
              {dernieresCreees.map((r) => (
                <li key={r.id} className="flex gap-3">
                  <span className={`mt-1.5 h-2.5 w-2.5 shrink-0 rounded-full ${r.statut === "annulee" ? "bg-rose-400" : r.statut === "terminee" ? "bg-emerald-400" : "bg-violet-400"}`} />
                  <div>
                    <p className="text-sm text-slate-200">{r.client_nom} — chambre {r.chambre_numero} ({r.nb_nuits} nuit{r.nb_nuits > 1 ? "s" : ""}, {formatEUR(toNumber(r.total))})</p>
                    <p className="text-xs text-slate-500">Créée le {formatDateFR(r.cree_le)} · {STATUT_RESERVATION_LABEL[r.statut]}</p>
                  </div>
                </li>
              ))}
            </ul>
          </CardContent>
        </Card>
        <div className="animate-fade-up xl:col-span-2" style={{ animationDelay: "440ms" }}>
          <ChatPanel compact />
        </div>
      </div>
    </div>
  );
}
