"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { BedDouble, Loader2, Lock, User } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { saveAuth, type Role } from "@/lib/auth";

export default function LoginPage() {
  const router = useRouter();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function doLogin(u: string, p: string) {
    setError("");
    setLoading(true);
    try {
      const res = await fetch("/api/django/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ username: u, password: p }),
      });
      const data = (await res.json().catch(() => ({}))) as {
        access?: string;
        role?: Role;
        username?: string;
        detail?: string;
      };
      if (!res.ok || !data.access) {
        setError(data.detail ?? "Identifiants incorrects. Vérifiez le nom d'utilisateur et le mot de passe.");
        return;
      }
      saveAuth(data.access, data.role ?? "Reader", data.username ?? u);
      router.push("/");
    } catch {
      setError("Impossible de joindre le serveur. Vérifiez que Django est démarré, puis réessayez.");
    } finally {
      setLoading(false);
    }
  }

  function submit(e: React.FormEvent) {
    e.preventDefault();
    void doLogin(username, password);
  }

  return (
    <div className="flex min-h-[70vh] items-center justify-center">
      <Card className="w-full max-w-md animate-fade-up border-white/10 bg-white/[.04] shadow-2xl shadow-violet-900/30">
        <CardHeader className="items-center text-center">
          <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-gradient-to-br from-violet-500 via-fuchsia-500 to-sky-400 shadow-lg shadow-violet-600/40">
            <BedDouble className="h-7 w-7 text-white" />
          </div>
          <CardTitle className="pt-2 text-2xl">Bienvenue sur HôtelIA</CardTitle>
          <CardDescription>Connectez-vous pour accéder à votre espace</CardDescription>
        </CardHeader>
        <CardContent className="space-y-5">
          <form className="space-y-4" onSubmit={submit}>
            <div className="space-y-1.5">
              <label htmlFor="username" className="text-sm font-medium text-slate-300">Nom d&apos;utilisateur</label>
              <div className="relative">
                <User className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
                <Input id="username" type="text" placeholder="admin" className="pl-10" value={username} onChange={(e) => setUsername(e.target.value)} required autoComplete="username" />
              </div>
            </div>
            <div className="space-y-1.5">
              <label htmlFor="password" className="text-sm font-medium text-slate-300">Mot de passe</label>
              <div className="relative">
                <Lock className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
                <Input id="password" type="password" placeholder="••••••••" className="pl-10" value={password} onChange={(e) => setPassword(e.target.value)} required autoComplete="current-password" />
              </div>
            </div>
            {error && <p role="alert" className="rounded-lg bg-rose-500/10 px-3 py-2 text-sm text-rose-300 ring-1 ring-rose-500/30">{error}</p>}
            <Button type="submit" className="w-full" size="lg" disabled={loading}>
              {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : "Se connecter"}
            </Button>
          </form>
          <div className="flex items-center gap-3 text-xs text-slate-500">
            <span className="h-px flex-1 bg-white/10" /> Accès démo — comptes Django <span className="h-px flex-1 bg-white/10" />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <Button variant="outline" disabled={loading} onClick={() => void doLogin("admin", "admin123")}>👑 Démo Admin</Button>
            <Button variant="outline" disabled={loading} onClick={() => void doLogin("reader", "reader123")}>📖 Démo Reader</Button>
          </div>
          <p className="text-center text-xs text-slate-500">Authentification réelle via Django (JWT). Le compte Reader est en lecture seule.</p>
        </CardContent>
      </Card>
    </div>
  );
}
