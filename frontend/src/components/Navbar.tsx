"use client";

import { useState } from "react";
import Link from "next/link";
import { Menu, X } from "lucide-react";
import { useRouter } from "next/navigation";
import { Button } from "@/components/ui/button";
import { logout } from "@/lib/auth";
import { displayName, useAuth } from "@/lib/useAuth";

const NAV_MOBILE = [
  { href: "/", label: "Dashboard" },
  { href: "/chambres", label: "Chambres" },
  { href: "/reservations", label: "Réservations" },
  { href: "/clients", label: "Clients" },
  { href: "/compteur", label: "Compteur" },
  { href: "/agent", label: "Agent IA" },
];

export function Navbar() {
  const [open, setOpen] = useState(false);
  const router = useRouter();
  const { ready, username, role } = useAuth();
  const connecte = ready && username !== null;
  return (
    <header className="sticky top-0 z-30 border-b border-white/5 bg-[#070b14]/80 backdrop-blur-xl">
      <div className="flex h-16 items-center gap-3 px-4 sm:px-6 lg:px-8">
        <Button variant="ghost" size="icon" className="lg:hidden" onClick={() => setOpen(!open)} aria-label="Menu">
          {open ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
        </Button>
        <div className="ml-auto flex items-center gap-2 sm:gap-3">
          <span className="hidden items-center gap-2 rounded-full border border-emerald-500/30 bg-emerald-500/10 px-3 py-1.5 text-xs font-medium text-emerald-300 md:flex">
            <span className="h-2 w-2 rounded-full bg-emerald-400 animate-pulse-dot" /> Système en ligne
          </span>
          {connecte ? (
            <div className="flex items-center gap-2.5 rounded-full border border-white/10 bg-white/5 py-1.5 pl-1.5 pr-3">
              <span className="flex h-8 w-8 items-center justify-center rounded-full bg-gradient-to-br from-sky-400 to-violet-500 text-sm font-bold text-white">{displayName(username).charAt(0)}</span>
              <span className="hidden text-left sm:block">
                <span className="block text-sm font-medium leading-none text-white">{displayName(username)}</span>
                <span className="block text-xs text-slate-500">{role}</span>
              </span>
            </div>
          ) : (
            <Link href="/login" className="rounded-full border border-white/10 bg-white/5 px-4 py-2 text-sm font-medium text-white transition hover:bg-white/10">Connexion</Link>
          )}
        </div>
      </div>
      {open && (
        <nav className="border-t border-white/5 px-4 py-3 lg:hidden">
          {NAV_MOBILE.map((l) => (
            <Link key={l.href} href={l.href} onClick={() => setOpen(false)} className="block rounded-lg px-3 py-2.5 text-sm font-medium text-slate-300 hover:bg-white/5 hover:text-white">
              {l.label}
            </Link>
          ))}
          {connecte ? (
            <button type="button" onClick={() => { setOpen(false); logout(); router.push("/login"); }} className="block w-full rounded-lg px-3 py-2.5 text-left text-sm font-medium text-slate-300 hover:bg-white/5 hover:text-white">
              Se déconnecter
            </button>
          ) : (
            <Link href="/login" onClick={() => setOpen(false)} className="block rounded-lg px-3 py-2.5 text-sm font-medium text-slate-300 hover:bg-white/5 hover:text-white">Connexion</Link>
          )}
        </nav>
      )}
    </header>
  );
}
