"use client";

import { useEffect, useState } from "react";
import { AUTH_EVENT, getRole, getUsername, type Role } from "./auth";

export interface AuthState {
  /** false tant que le composant n'est pas monté (évite un décalage d'hydratation). */
  ready: boolean;
  username: string | null;
  role: Role | null;
}

/**
 * Utilisateur connecté (localStorage), mis à jour à la connexion / déconnexion
 * (même onglet via AUTH_EVENT, autres onglets via l'évènement « storage »).
 * La Sidebar et la Navbar vivent dans le layout et ne se remontent pas
 * quand on change de page : sans ça elles resteraient figées sur l'ancien compte.
 */
export function useAuth(): AuthState {
  const [state, setState] = useState<AuthState>({ ready: false, username: null, role: null });

  useEffect(() => {
    const sync = () => setState({ ready: true, username: getUsername(), role: getRole() });
    sync();
    window.addEventListener(AUTH_EVENT, sync);
    window.addEventListener("storage", sync);
    return () => {
      window.removeEventListener(AUTH_EVENT, sync);
      window.removeEventListener("storage", sync);
    };
  }, []);

  return state;
}

/** « admin » -> « Admin » ; « sophie.martin » -> « Sophie.martin ». */
export function displayName(username: string | null): string {
  if (!username) return "Invité";
  return username.charAt(0).toUpperCase() + username.slice(1);
}
