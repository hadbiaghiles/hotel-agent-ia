import type { Metadata } from "next";
import "./globals.css";
import { Sidebar } from "@/components/Sidebar";
import { Navbar } from "@/components/Navbar";

export const metadata: Metadata = {
  title: "HôtelIA — CRM · ERP · Agent IA",
  description: "Application métier : hôtel, chambres, réservations, clients et agent IA.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="fr" className="dark">
      <body>
        <div className="pointer-events-none fixed inset-0 -z-10">
          <div className="absolute -top-32 left-1/3 h-96 w-96 rounded-full bg-violet-600/20 blur-[120px]" />
          <div className="absolute bottom-0 right-0 h-80 w-80 rounded-full bg-sky-500/10 blur-[100px]" />
        </div>
        <Sidebar />
        <div className="lg:pl-64">
          <Navbar />
          <main className="mx-auto w-full max-w-7xl px-4 py-6 sm:px-6 lg:px-8 lg:py-8">{children}</main>
          <footer className="border-t border-white/5 px-8 py-5 text-center text-xs text-slate-600">
            HôtelIA — TP Agent IA · Next.js 15 · Données en direct — API Django · © 2026
          </footer>
        </div>
      </body>
    </html>
  );
}
