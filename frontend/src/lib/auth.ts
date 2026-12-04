// Authentification JWT (Django) côté client.
// Le token est stocké en localStorage ; aucun mot de passe n'est stocké.
// Le rôle est une indication d'affichage (Admin / Reader) : c'est Django
// qui fait foi côté serveur (écriture réservée au groupe Admin -> 403).

export type Role = "Admin" | "Reader";

const TOKEN_KEY = "hotel_jwt";
const ROLE_KEY = "hotel_role";
const USER_KEY = "hotel_user";

/** Évènement émis à chaque connexion / déconnexion (même onglet). */
export const AUTH_EVENT = "hotel-auth-changed";

function notifyAuthChanged(): void {
  if (typeof window !== "undefined") window.dispatchEvent(new Event(AUTH_EVENT));
}

export function saveAuth(access: string, role: Role, username: string): void {
  if (typeof window === "undefined") return;
  localStorage.setItem(TOKEN_KEY, access);
  localStorage.setItem(ROLE_KEY, role);
  localStorage.setItem(USER_KEY, username);
  notifyAuthChanged();
}

export function getToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem(TOKEN_KEY);
}

export function getRole(): Role | null {
  if (typeof window === "undefined") return null;
  const r = localStorage.getItem(ROLE_KEY);
  return r === "Admin" || r === "Reader" ? r : null;
}

export function getUsername(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem(USER_KEY);
}

export function isLoggedIn(): boolean {
  return getToken() !== null;
}

export function isAdmin(): boolean {
  return getRole() === "Admin";
}

export function isReader(): boolean {
  return getRole() === "Reader";
}

export function logout(): void {
  if (typeof window === "undefined") return;
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(ROLE_KEY);
  localStorage.removeItem(USER_KEY);
  notifyAuthChanged();
}
