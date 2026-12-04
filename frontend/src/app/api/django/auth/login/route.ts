// POST /api/django/auth/login — relaie vers Django POST /api/auth/token/.
// Renvoie { access, refresh, username, role }. Le rôle vient de Django
// (GET /api/auth/me/ : groupe Admin ou superuser -> Admin, sinon Reader) et
// non du nom d'utilisateur. Si /me/ est injoignable, on retombe sur le rôle
// de moindre privilège (Reader) ; Django reste de toute façon seul juge de
// l'autorisation (toute écriture Reader -> 403). Aucun mot de passe en dur :
// les identifiants arrivent dans le corps de la requête.
import { NextResponse } from "next/server";
import { DJANGO_API_URL } from "../../djangoApi";

export async function POST(req: Request) {
  const { username, password } = (await req.json().catch(() => ({}))) as {
    username?: string;
    password?: string;
  };
  if (!username?.trim() || !password) {
    return NextResponse.json({ detail: "Nom d'utilisateur et mot de passe obligatoires." }, { status: 400 });
  }
  let res: Response;
  try {
    res = await fetch(`${DJANGO_API_URL}/api/auth/token/`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ username: username.trim(), password }),
      signal: AbortSignal.timeout(15000),
    });
  } catch (err) {
    const isTimeout = err instanceof Error && err.name === "TimeoutError";
    return NextResponse.json(
      { detail: isTimeout ? "Django ne répond pas (délai de 15 s dépassé)." : "Django indisponible." },
      { status: isTimeout ? 504 : 502 }
    );
  }
  const data = (await res.json().catch(() => ({}))) as { access?: string; refresh?: string; detail?: string };
  if (!res.ok || !data.access) {
    return NextResponse.json(
      { detail: data.detail ?? "Identifiants incorrects." },
      { status: res.status === 401 ? 401 : res.status }
    );
  }
  let role: "Admin" | "Reader" = "Reader";
  let nom = username.trim();
  try {
    const me = await fetch(`${DJANGO_API_URL}/api/auth/me/`, {
      headers: { Authorization: `Bearer ${data.access}` },
      signal: AbortSignal.timeout(15000),
    });
    if (me.ok) {
      const info = (await me.json()) as { username?: string; role?: string };
      if (info.role === "Admin") role = "Admin";
      if (info.username) nom = info.username;
    }
  } catch {
    // /me/ indisponible : rôle Reader par défaut (moindre privilège).
  }
  return NextResponse.json({ access: data.access, refresh: data.refresh, username: nom, role });
}
