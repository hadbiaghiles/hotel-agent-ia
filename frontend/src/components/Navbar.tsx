"use client";

import { useState } from "react";
import Link from "next/link";
import { Bell, Menu, Search, X } from "lucide-react";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";

const NAV_MOBILE = [
  { href: "/", label: "Dashboard" },
  { href: "/chambres", label: "Chambres" },
  { href: "/reservations", label: "Réservations" },
  { href: "/clients", label: "Clients" },
  { href: "/compteur", label: "Compteur" },
  { href: "/agent", label: "Agent IA" },
  { href: "/login", label: "Connexion" },
];

export function Navbar() {
  const [open, setOpen] = useState(false);
  const [notif, setNotif] = useState(true);
  return (
    <header className="sticky top-0 z-30 border-b border-[#E9E0CF] bg-[#FAF7F0]/85 backdrop-blur-xl">
      <div className="flex h-16 items-center gap-3 px-4 sm:px-6 lg:px-8">
        <Button variant="ghost" size="icon" className="lg:hidden" onClick={() => setOpen(!open)} aria-label="Menu">
          {open ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
        </Button>
        <div className="relative hidden w-full max-w-md sm:block">
          <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[#A89B87]" />
          <Input placeholder="Rechercher une chambre, un client, une réservation…" className="pl-10" />
        </div>
        <div className="ml-auto flex items-center gap-2 sm:gap-3">
          <span className="hidden items-center gap-2 rounded-full border border-emerald-600/30 bg-emerald-600/10 px-3 py-1.5 text-xs font-medium text-emerald-700 md:flex">
            <span className="h-2 w-2 rounded-full bg-emerald-500 animate-pulse-dot" /> Système en ligne
          </span>
          <Button variant="ghost" size="icon" className="relative" onClick={() => setNotif(false)} aria-label="Notifications">
            <Bell className="h-5 w-5" />
            {notif && <span className="absolute right-2 top-2 flex h-4 w-4 items-center justify-center rounded-full bg-[#A8853F] text-[10px] font-bold text-white">3</span>}
          </Button>
          <Link href="/login" className="flex items-center gap-2.5 rounded-full border border-[#E9E0CF] bg-white py-1.5 pl-1.5 pr-3 transition hover:bg-[#F6EEDC]">
            <span className="flex h-8 w-8 items-center justify-center rounded-full bg-[#A8853F] text-sm font-bold text-white">A</span>
            <span className="hidden text-left sm:block">
              <span className="block text-sm font-medium leading-none text-[#2B2620]">Aghiles</span>
              <span className="block text-xs text-[#8A7F70]">Admin</span>
            </span>
          </Link>
        </div>
      </div>
      {open && (
        <nav className="border-t border-[#E9E0CF] px-4 py-3 lg:hidden">
          {NAV_MOBILE.map((l) => (
            <Link key={l.href} href={l.href} onClick={() => setOpen(false)} className="block rounded-lg px-3 py-2.5 text-sm font-medium text-[#6B6156] hover:bg-[#F6EEDC] hover:text-[#2B2620]">
              {l.label}
            </Link>
          ))}
        </nav>
      )}
    </header>
  );
}
