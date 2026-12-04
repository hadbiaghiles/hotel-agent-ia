// Client HTTP vers Django via le BFF Next.js (/api/django/*).
// Le JWT est lu dans localStorage et envoyé en header Authorization.
// 401 -> redirection vers /login. Pagination DRF (results + count + next)
// suivie jusqu'au bout pour retourner des tableaux complets.

import { getToken, logout } from "./auth";
import type { Chambre, Client, Paiement, Reservation, ServiceReservation } from "./data";

export class UnauthorizedError extends Error {
  constructor() {
    super("Session expirée ou non authentifié.");
    this.name = "UnauthorizedError";
  }
}

async function fetchDjango<T>(path: string, init?: RequestInit): Promise<T> {
  const token = getToken();
  const res = await fetch(`/api/django/${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...(init?.headers ?? {}),
    },
  });
  if (res.status === 401) {
    logout();
    if (typeof window !== "undefined") window.location.assign("/login");
    throw new UnauthorizedError();
  }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const detail =
      typeof (data as { detail?: unknown }).detail === "string"
        ? (data as { detail: string }).detail
        : `Erreur Django (${res.status}).`;
    throw new Error(detail);
  }
  return data as T;
}

/** Suit la pagination DRF : retourne tous les `results` (page 1, 2, ...). */
async function fetchAll<T>(path: string): Promise<T[]> {
  const first = await fetchDjango<{ results?: T[]; next?: string | null } | T[]>(path);
  if (Array.isArray(first)) return first;
  const items: T[] = [...(first.results ?? [])];
  let next = first.next ?? null;
  while (next) {
    // `next` est une URL absolue Django : on la convertit en chemin BFF.
    const url = new URL(next);
    const idx = url.pathname.indexOf("/api/");
    const rel = (idx >= 0 ? url.pathname.slice(idx + 5) : url.pathname.replace(/^\//, "")).replace(/\/$/, "");
    const page = await fetchDjango<{ results?: T[]; next?: string | null }>(`${rel}${url.search}`);
    items.push(...(page.results ?? []));
    next = page.next ?? null;
  }
  return items;
}

export function fetchChambres(): Promise<Chambre[]> {
  return fetchAll<Chambre>("chambres");
}

export function fetchReservations(): Promise<Reservation[]> {
  return fetchAll<Reservation>("reservations");
}

export function fetchClients(): Promise<Client[]> {
  return fetchAll<Client>("clients");
}

export function fetchPaiements(): Promise<Paiement[]> {
  return fetchAll<Paiement>("paiements");
}

export function fetchServices(): Promise<ServiceReservation[]> {
  return fetchAll<ServiceReservation>("services");
}

export function fetchDisponibilites(arrivee: string, depart: string): Promise<Chambre[]> {
  const q = new URLSearchParams({ arrivee, depart });
  return fetchAll<Chambre>(`chambres/disponibles?${q.toString()}`);
}
