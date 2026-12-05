// Types alignés sur les réponses Django (DRF) + helpers de formatage et
// d'agrégation. AUCUNE donnée en dur ici : tout vient du BFF /api/django.
// Les agrégats sont des fonctions pures qui prennent les tableaux en entrée.

// --- Types Django (valeurs brutes : codes minuscules, montants en string) ---

export type TypeChambre = "Standard" | "Deluxe" | "Suite" | "Familiale";
export type StatutChambreDjango = "libre" | "occupee" | "maintenance";
export type StatutReservationDjango = "confirmee" | "terminee" | "annulee";

export interface Chambre {
  id: number;
  numero: string;
  type: TypeChambre;
  capacite: number;
  prix_nuit: string; // ex. "65.00"
  photo_url: string; // ex. "/chambres/101.jpg"
  statut: StatutChambreDjango;
}

export interface Client {
  id: number;
  nom: string;
  email: string;
  telephone: string;
}

export interface Reservation {
  id: number;
  client: number;
  chambre: number;
  date_arrivee: string; // ISO YYYY-MM-DD
  date_depart: string; // ISO YYYY-MM-DD
  statut: StatutReservationDjango;
  nb_personnes: number;
  total: string; // ex. "215.00"
  cree_le: string;
  modifie_le: string;
  client_nom: string;
  chambre_numero: string;
  nb_nuits: number;
}

export interface Paiement {
  id: number;
  reservation: number;
  montant: string;
  methode: "carte" | "especes" | "virement";
  statut: "paye" | "en_attente" | "rembourse";
  date_paiement: string;
}

export interface ServiceReservation {
  id: number;
  nom: string;
  prix: string;
  description: string;
  reservation: number | null;
}

// Libellés français des codes Django.
export const STATUT_CHAMBRE_LABEL: Record<StatutChambreDjango, string> = {
  libre: "Libre",
  occupee: "Occupée",
  maintenance: "En maintenance",
};

export const STATUT_RESERVATION_LABEL: Record<StatutReservationDjango, string> = {
  confirmee: "Confirmée",
  terminee: "Terminée",
  annulee: "Annulée",
};

export const MOIS_FR = ["Janv.", "Févr.", "Mars", "Avr.", "Mai", "Juin", "Juil.", "Août", "Sept.", "Oct.", "Nov.", "Déc."];

/** Date du jour réelle (ISO YYYY-MM-DD, fuseau local). */
export function aujourdhuiISO(): string {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

export function formatDateFR(iso: string): string {
  if (!iso) return "—";
  const d = new Date(iso.length === 10 ? `${iso}T12:00:00` : iso);
  if (Number.isNaN(d.getTime())) return iso;
  return new Intl.DateTimeFormat("fr-FR", { day: "numeric", month: "short", year: "numeric" }).format(d);
}

export function formatEUR(n: number | string): string {
  return `${Number(n).toLocaleString("fr-FR")} €`;
}

export function toNumber(v: string | number): number {
  return typeof v === "number" ? v : parseFloat(v) || 0;
}

// --- Agrégats (fonctions pures, calculées depuis les tableaux Django) ---

export function chambresLibres(chambres: Chambre[]): Chambre[] {
  return chambres.filter((c) => c.statut === "libre");
}

/** Taux d'occupation instantané (%) : chambres occupées / total. */
export function tauxOccupation(chambres: Chambre[]): number {
  if (chambres.length === 0) return 0;
  const occupees = chambres.filter((c) => c.statut === "occupee").length;
  return Math.round((occupees / chambres.length) * 100);
}

/** Revenus totaux : somme des totaux des réservations non annulées. */
export function revenusTotaux(reservations: Reservation[]): number {
  return reservations
    .filter((r) => r.statut !== "annulee")
    .reduce((s, r) => s + toNumber(r.total), 0);
}

/** Réservations en cours : confirmées et dont le séjour couvre la date donnée. */
export function reservationsEnCours(reservations: Reservation[], dateISO: string): Reservation[] {
  return reservations.filter(
    (r) => r.statut === "confirmee" && r.date_arrivee <= dateISO && dateISO < r.date_depart
  );
}

/** Revenus par mois d'arrivée (année donnée), réservations non annulées. */
export function revenusParMois(reservations: Reservation[], annee: number): { mois: string; revenus: number }[] {
  return MOIS_FR.map((mois, i) => ({
    mois,
    revenus: reservations
      .filter((r) => r.statut !== "annulee" && r.date_arrivee.startsWith(`${annee}-${String(i + 1).padStart(2, "0")}`))
      .reduce((s, r) => s + toNumber(r.total), 0),
  }));
}

/** Revenus par type de chambre (réservations non annulées). */
export function revenusParType(
  chambres: Chambre[],
  reservations: Reservation[]
): { type: string; revenus: number }[] {
  const typeParNumero = new Map(chambres.map((c) => [c.numero, c.type]));
  const totaux = new Map<TypeChambre, number>();
  for (const r of reservations) {
    if (r.statut === "annulee") continue;
    const type = typeParNumero.get(r.chambre_numero);
    if (!type) continue;
    totaux.set(type, (totaux.get(type) ?? 0) + toNumber(r.total));
  }
  return (["Standard", "Deluxe", "Suite", "Familiale"] as TypeChambre[]).map((type) => ({
    type,
    revenus: totaux.get(type) ?? 0,
  }));
}

/** Répartition des réservations par statut (camembert). */
export function statutsReservations(reservations: Reservation[]): { name: string; value: number }[] {
  return (["confirmee", "terminee", "annulee"] as StatutReservationDjango[]).map((s) => ({
    name: STATUT_RESERVATION_LABEL[s],
    value: reservations.filter((r) => r.statut === s).length,
  }));
}

/** Les n réservations les plus récentes (par date d'arrivée desc). */
export function dernieresReservations(reservations: Reservation[], n: number): Reservation[] {
  return [...reservations].sort((a, b) => (a.date_arrivee < b.date_arrivee ? 1 : -1)).slice(0, n);
}

/** Stats d'un client, calculées depuis ses réservations. */
export function statsClient(clientId: number, reservations: Reservation[]): {
  sejours: number;
  depenseTotale: number;
  derniereVisite: string | null;
} {
  const resas = reservations.filter((r) => r.client === clientId && r.statut !== "annulee");
  const derniere = resas.reduce<string | null>(
    (max, r) => (!max || r.date_depart > max ? r.date_depart : max),
    null
  );
  return {
    sejours: resas.length,
    depenseTotale: resas.reduce((s, r) => s + toNumber(r.total), 0),
    derniereVisite: derniere,
  };
}
