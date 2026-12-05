"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { BedDouble, Bot, Calculator, CalendarCheck, Home, LogIn, Sparkles, Users } from "lucide-react";
import { cn } from "@/lib/utils";

const NAV = [
  { href: "/", label: "Dashboard", icon: Home },
  { href: "/chambres", label: "Chambres", icon: BedDouble },
  { href: "/reservations", label: "Réservations", icon: CalendarCheck },
  { href: "/clients", label: "Clients", icon: Users },
  { href: "/compteur", label: "Compteur", icon: Calculator },
  { href: "/agent", label: "Agent IA", icon: Bot },
  { href: "/login", label: "Connexion", icon: LogIn },
];

export function Sidebar() {
  const pathname = usePathname();
  return (
    <aside className="fixed inset-y-0 left-0 z-40 hidden w-64 flex-col border-r border-[#E9E0CF] bg-[#FDFAF3]/95 backdrop-blur lg:flex">
      <div className="flex items-center gap-3 px-6 pt-7 pb-6">
        <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-[#A8853F] shadow-lg shadow-[#A8853F]/30">
          <BedDouble className="h-6 w-6 text-white" />
        </div>
        <div>
          <p className="font-serif text-2xl font-semibold leading-tight text-[#2B2620]">Hôtel<span className="gradient-text">IA</span></p>
          <p className="whitespace-nowrap text-[10px] uppercase tracking-[0.14em] text-[#8A7F70]">CRM · ERP · Agent IA</p>
        </div>
      </div>

      <nav className="flex-1 space-y-1 px-3">
        <p className="px-3 pb-2 text-[11px] font-semibold uppercase tracking-widest text-[#8A7F70]">Menu principal</p>
        {NAV.map(({ href, label, icon: Icon }) => {
          const active = pathname === href;
          return (
            <Link
              key={href}
              href={href}
              className={cn(
                "group flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition-all",
                active
                  ? "bg-[#F6EEDC] text-[#2B2620] shadow-inner ring-1 ring-[#A8853F]/40"
                  : "text-[#6B6156] hover:bg-[#F6EEDC]/60 hover:text-[#2B2620]"
              )}
            >
              <Icon className={cn("h-5 w-5", active ? "text-[#A8853F]" : "text-[#A89B87] group-hover:text-[#8C6D2F]")} />
              {label}
              {active && <span className="ml-auto h-2 w-2 rounded-full bg-[#A8853F]" />}
            </Link>
          );
        })}
      </nav>

      <div className="m-4 rounded-2xl border border-[#E9E0CF] bg-[#F6EEDC] p-4">
        <div className="flex items-center gap-2 text-sm font-semibold text-[#2B2620]">
          <Sparkles className="h-4 w-4 text-[#A8853F]" /> Agent IA
        </div>
        <p className="mt-1.5 text-xs leading-relaxed text-[#8A7F70]">
          Posez vos questions sur l&apos;hôtel, les chambres et les réservations.
        </p>
        <Link href="/agent" className="mt-3 inline-flex items-center gap-1.5 rounded-lg bg-[#A8853F] px-3 py-2 text-xs font-semibold text-white hover:bg-[#8C6D2F]">
          <Bot className="h-3.5 w-3.5" /> Ouvrir l&apos;agent
        </Link>
      </div>

      <div className="flex items-center gap-3 border-t border-[#E9E0CF] px-6 py-4">
        <div className="flex h-9 w-9 items-center justify-center rounded-full bg-[#A8853F] text-sm font-bold text-white">A</div>
        <div className="min-w-0">
          <p className="truncate text-sm font-medium text-[#2B2620]">Aghiles</p>
          <p className="text-xs text-[#8A7F70]">Administrateur</p>
        </div>
        <BedDouble className="ml-auto h-4 w-4 text-[#A89B87]" />
      </div>
    </aside>
  );
}
