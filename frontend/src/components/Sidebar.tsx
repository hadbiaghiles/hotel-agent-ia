"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { BedDouble, Bot, Calculator, CalendarCheck, Home, LogIn, LogOut, Sparkles, Users } from "lucide-react";
import { cn } from "@/lib/utils";
import { logout } from "@/lib/auth";
import { displayName, useAuth } from "@/lib/useAuth";

const NAV = [
  { href: "/", label: "Dashboard", icon: Home },
  { href: "/chambres", label: "Chambres", icon: BedDouble },
  { href: "/reservations", label: "Réservations", icon: CalendarCheck },
  { href: "/clients", label: "Clients", icon: Users },
  { href: "/compteur", label: "Compteur", icon: Calculator },
  { href: "/agent", label: "Agent IA", icon: Bot },
];

export function Sidebar() {
  const pathname = usePathname();
  const router = useRouter();
  const { ready, username, role } = useAuth();
  const connecte = ready && username !== null;
  return (
    <aside className="fixed inset-y-0 left-0 z-40 hidden w-64 flex-col border-r border-white/5 bg-[#0a0f1e]/95 backdrop-blur lg:flex">
      <div className="flex items-center gap-3 px-6 pt-7 pb-6">
        <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-gradient-to-br from-violet-500 via-fuchsia-500 to-sky-400 shadow-lg shadow-violet-600/40">
          <BedDouble className="h-6 w-6 text-white" />
        </div>
        <div>
          <p className="text-lg font-bold leading-tight text-white">Hôtel<span className="gradient-text">IA</span></p>
          <p className="text-[11px] uppercase tracking-[0.18em] text-slate-500">CRM · ERP · Agent IA</p>
        </div>
      </div>

      <nav className="flex-1 space-y-1 px-3">
        <p className="px-3 pb-2 text-[11px] font-semibold uppercase tracking-widest text-slate-500">Menu principal</p>
        {NAV.map(({ href, label, icon: Icon }) => {
          const active = pathname === href;
          return (
            <Link
              key={href}
              href={href}
              className={cn(
                "group flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition-all",
                active
                  ? "bg-gradient-to-r from-violet-600/25 to-fuchsia-600/10 text-white shadow-inner ring-1 ring-violet-500/30"
                  : "text-slate-400 hover:bg-white/5 hover:text-white"
              )}
            >
              <Icon className={cn("h-5 w-5", active ? "text-violet-300" : "text-slate-500 group-hover:text-slate-300")} />
              {label}
              {active && <span className="ml-auto h-2 w-2 rounded-full bg-violet-400" />}
            </Link>
          );
        })}
      </nav>

      <div className="m-4 rounded-2xl border border-violet-500/20 bg-gradient-to-br from-violet-600/20 to-fuchsia-600/10 p-4">
        <div className="flex items-center gap-2 text-sm font-semibold text-white">
          <Sparkles className="h-4 w-4 text-violet-300" /> Agent IA
        </div>
        <p className="mt-1.5 text-xs leading-relaxed text-slate-400">
          Posez vos questions sur l&apos;hôtel, les chambres et les réservations.
        </p>
        <Link href="/agent" className="mt-3 inline-flex items-center gap-1.5 rounded-lg bg-violet-600 px-3 py-2 text-xs font-semibold text-white hover:bg-violet-500">
          <Bot className="h-3.5 w-3.5" /> Ouvrir l&apos;agent
        </Link>
      </div>

      <div className="flex items-center gap-3 border-t border-white/5 px-6 py-4">
        {connecte ? (
          <>
            <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-sky-400 to-violet-500 text-sm font-bold text-white">
              {displayName(username).charAt(0)}
            </div>
            <div className="min-w-0">
              <p className="truncate text-sm font-medium text-white">{displayName(username)}</p>
              <p className="text-xs text-slate-500">{role === "Admin" ? "Administrateur" : "Lecteur (lecture seule)"}</p>
            </div>
            <button
              type="button"
              onClick={() => { logout(); router.push("/login"); }}
              className="ml-auto rounded-lg p-2 text-slate-500 transition hover:bg-white/10 hover:text-white"
              aria-label="Se déconnecter"
              title="Se déconnecter"
            >
              <LogOut className="h-4 w-4" />
            </button>
          </>
        ) : (
          <Link href="/login" className="flex w-full items-center gap-3 text-sm font-medium text-slate-300 hover:text-white">
            <LogIn className="h-5 w-5 text-slate-500" /> Connexion
          </Link>
        )}
      </div>
    </aside>
  );
}
