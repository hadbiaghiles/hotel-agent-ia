"""Outils hôtel — données en mémoire, testables sans clé LLM.

Jeu de données AUTONOME (mode sans JWT et endpoints /hotel/*), distinct
du seed Django : les numéros et prix de chambres ne sont pas les mêmes.
Avec un JWT, l'agent n'utilise JAMAIS ces données mais l'API Django.
- 8 chambres : 101 Standard 69 €, 102 Standard 69 €, 201 Deluxe 119 €,
  202 Deluxe 119 €, 203 Deluxe 129 €, 301 Suite 219 €, 302 Suite 249 €,
  401 Familiale 159 €.
- Quelques réservations d'exemple en 2026 (dont une annulée, qui ne
  bloque donc plus sa chambre).

Règles :
- Une chambre est libre si aucune réservation *confirmée* ne chevauche
  les dates demandées. Chevauchement : arrivee < depart_existant
  ET depart > arrivee_existante (le jour du départ libère la chambre).
- Total d'une réservation = nuits × prix/nuit + services (chaque
  service est facturé une fois par séjour).
- Annuler une réservation passe son statut à "annulee" et libère
  la chambre pour les dates concernées.
"""

from __future__ import annotations

from datetime import date

import django_client as _django

# ---------------------------------------------------------------------------
# Données en mémoire
# ---------------------------------------------------------------------------

CHAMBRES: list[dict] = [
    {"numero": 101, "type": "Standard", "prix_nuit": 69, "capacite": 2},
    {"numero": 102, "type": "Standard", "prix_nuit": 69, "capacite": 2},
    {"numero": 201, "type": "Deluxe", "prix_nuit": 119, "capacite": 2},
    {"numero": 202, "type": "Deluxe", "prix_nuit": 119, "capacite": 2},
    {"numero": 203, "type": "Deluxe", "prix_nuit": 129, "capacite": 3},
    {"numero": 301, "type": "Suite", "prix_nuit": 219, "capacite": 3},
    {"numero": 302, "type": "Suite", "prix_nuit": 249, "capacite": 4},
    {"numero": 401, "type": "Familiale", "prix_nuit": 159, "capacite": 4},
]

# Services optionnels, prix facturé une fois par séjour.
SERVICES: dict[str, int] = {
    "petit-dejeuner": 12,
    "parking": 8,
    "spa": 25,
    "menage": 15,
}

_STATUTS = ("confirmee", "annulee")


def _seed_reservations() -> list[dict]:
    """Réservations d'exemple (2026) — état initial, restauré par reset_data()."""
    return [
        {
            "id": "RES-2026-0001",
            "client": "Marie Dupont",
            "email": "marie.dupont@exemple.fr",
            "chambre_numero": 101,
            "arrivee": "2026-12-20",
            "depart": "2026-12-23",
            "nb_personnes": 2,
            "services": ["petit-dejeuner"],
            "nuits": 3,
            "total": 3 * 69 + 12,  # 219 €
            "statut": "confirmee",
        },
        {
            "id": "RES-2026-0002",
            "client": "Jean Martin",
            "email": "jean.martin@exemple.fr",
            "chambre_numero": 201,
            "arrivee": "2026-11-30",
            "depart": "2026-12-02",
            "nb_personnes": 1,
            "services": [],
            "nuits": 2,
            "total": 2 * 119,  # 238 €
            "statut": "confirmee",
        },
        {
            "id": "RES-2026-0003",
            "client": "Sophie Bernard",
            "email": "sophie.bernard@exemple.fr",
            "chambre_numero": 301,
            "arrivee": "2026-12-24",
            "depart": "2026-12-27",
            "nb_personnes": 2,
            "services": ["parking", "spa"],
            "nuits": 3,
            "total": 3 * 219 + 8 + 25,  # 690 €
            "statut": "confirmee",
        },
        {
            "id": "RES-2026-0004",
            "client": "Paul Leroy",
            "email": "paul.leroy@exemple.fr",
            "chambre_numero": 102,
            "arrivee": "2026-12-01",
            "depart": "2026-12-03",
            "nb_personnes": 2,
            "services": [],
            "nuits": 2,
            "total": 2 * 69,  # 138 €
            "statut": "annulee",  # annulée : la 102 est libre sur ces dates
        },
    ]


RESERVATIONS: list[dict] = _seed_reservations()
_next_id = 5


def reset_data() -> None:
    """Restaure le jeu de données initial (utile pour les tests)."""
    global _next_id
    RESERVATIONS.clear()
    RESERVATIONS.extend(_seed_reservations())
    _next_id = 5


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _parse_date(value: str, champ: str) -> date:
    """Parse une date « AAAA-MM-JJ », sinon ValueError en français."""
    try:
        return date.fromisoformat(str(value))
    except (ValueError, TypeError):
        raise ValueError(
            f"date invalide pour « {champ} » : « {value} » "
            "(format attendu : AAAA-MM-JJ, ex. 2026-12-20)"
        ) from None


def _valider_periode(arrivee: str, depart: str) -> tuple[date, date, int]:
    """Valide arrivee < depart, renvoie (arrivee, depart, nuits)."""
    debut = _parse_date(arrivee, "arrivee")
    fin = _parse_date(depart, "depart")
    if fin <= debut:
        raise ValueError(
            "la date de départ doit être après la date d'arrivée "
            f"(arrivée {arrivee}, départ {depart})"
        )
    return debut, fin, (fin - debut).days


def _chevauche(a1: date, d1: date, a2: date, d2: date) -> bool:
    """Vrai si les deux séjours [a1, d1[ et [a2, d2[ se chevauchent."""
    return a1 < d2 and d1 > a2


def _chambre_par_numero(numero: int) -> dict:
    for chambre in CHAMBRES:
        if chambre["numero"] == numero:
            return chambre
    raise ValueError(f"chambre {numero} inexistante (chambres : 101, 102, 201, 202, 203, 301, 302, 401)")


def _reservation_par_id(reservation_id: str) -> dict:
    for resa in RESERVATIONS:
        if resa["id"] == reservation_id:
            return resa
    raise KeyError(f"réservation {reservation_id} introuvable")


# ---------------------------------------------------------------------------
# Outils exposés à l'agent (et aux endpoints REST /hotel/*)
# ---------------------------------------------------------------------------

def verifier_disponibilite(
    arrivee: str, depart: str, type_chambre: str | None = None
) -> dict:
    """Chambres libres sur [arrivee, depart[ (départ exclu).

    arrivee, depart : « AAAA-MM-JJ ». type_chambre : filtre optionnel
    (« Standard », « Deluxe », « Suite », « Familiale »).
    Une chambre est libre si aucune réservation *confirmée* ne chevauche
    les dates. Renvoie les chambres libres avec leur prix par nuit.
    """
    debut, fin, nuits = _valider_periode(arrivee, depart)
    libres = []
    for chambre in CHAMBRES:
        if type_chambre and chambre["type"].lower() != type_chambre.lower():
            continue
        occupee = False
        for resa in RESERVATIONS:
            if resa["chambre_numero"] != chambre["numero"]:
                continue
            if resa["statut"] != "confirmee":
                continue
            if _chevauche(
                debut, fin,
                date.fromisoformat(resa["arrivee"]),
                date.fromisoformat(resa["depart"]),
            ):
                occupee = True
                break
        if not occupee:
            libres.append(dict(chambre))
    return {
        "arrivee": arrivee,
        "depart": depart,
        "nuits": nuits,
        "type": type_chambre,
        "chambres_disponibles": libres,
    }


def creer_reservation(
    client: str | dict,
    chambre_numero: int,
    arrivee: str,
    depart: str,
    nb_personnes: int,
    services: list[str] | None = None,
) -> dict:
    """Crée une réservation confirmée.

    client : nom du client (str) ou {"nom": ..., "email": ...}.
    services : noms parmi petit-dejeuner (12 €), parking (8 €),
    spa (25 €), menage (15 €) — facturés une fois par séjour.
    Total = nuits × prix/nuit + services.
    Lève ValueError si les dates sont invalides, la chambre est
    inexistante, pleine, ou déjà réservée sur ces dates.
    """
    nom = client["nom"] if isinstance(client, dict) else str(client)
    email = client.get("email") if isinstance(client, dict) else None
    if not nom.strip():
        raise ValueError("le nom du client est obligatoire")
    if nb_personnes < 1:
        raise ValueError("le nombre de personnes doit être au moins 1")

    chambre = _chambre_par_numero(int(chambre_numero))
    if nb_personnes > chambre["capacite"]:
        raise ValueError(
            f"la chambre {chambre_numero} accueille au maximum "
            f"{chambre['capacite']} personne(s)"
        )

    debut, fin, nuits = _valider_periode(arrivee, depart)

    # Refus du chevauchement avec une réservation confirmée.
    for resa in RESERVATIONS:
        if resa["chambre_numero"] != chambre["numero"]:
            continue
        if resa["statut"] != "confirmee":
            continue
        if _chevauche(
            debut, fin,
            date.fromisoformat(resa["arrivee"]),
            date.fromisoformat(resa["depart"]),
        ):
            raise ValueError(
                f"la chambre {chambre_numero} est déjà réservée "
                f"du {resa['arrivee']} au {resa['depart']} "
                f"(réservation {resa['id']})"
            )

    services = [_django.normaliser_service(s) for s in (services or [])]
    inconnus = [s for s in services if s not in SERVICES]
    if inconnus:
        raise ValueError(
            f"service(s) inconnu(s) : {', '.join(inconnus)} "
            f"(services possibles : {', '.join(SERVICES)})"
        )
    total_services = sum(SERVICES[s] for s in services)
    total = nuits * chambre["prix_nuit"] + total_services

    global _next_id
    reservation = {
        "id": f"RES-2026-{_next_id:04d}",
        "client": nom,
        "email": email,
        "chambre_numero": chambre["numero"],
        "arrivee": arrivee,
        "depart": depart,
        "nb_personnes": nb_personnes,
        "services": services,
        "nuits": nuits,
        "total": total,
        "statut": "confirmee",
    }
    _next_id += 1
    RESERVATIONS.append(reservation)
    return dict(reservation)


def annuler_reservation(reservation_id: str) -> dict:
    """Passe une réservation au statut « annulee » (libère la chambre).

    Lève KeyError si l'id est introuvable, ValueError si la
    réservation est déjà annulée.
    """
    resa = _reservation_par_id(reservation_id)
    if resa["statut"] == "annulee":
        raise ValueError(f"la réservation {reservation_id} est déjà annulée")
    resa["statut"] = "annulee"
    return dict(resa)


def lister_reservations(statut: str | None = None) -> list[dict]:
    """Toutes les réservations, filtrées par statut si précisé."""
    if statut:
        if statut not in _STATUTS:
            raise ValueError(
                f"statut invalide : « {statut} » "
                "(statuts possibles : confirmee, annulee)"
            )
        return [dict(r) for r in RESERVATIONS if r["statut"] == statut]
    return [dict(r) for r in RESERVATIONS]


def preparer_mail_confirmation(reservation: dict) -> dict:
    """Texte de mail de confirmation en français (objet + corps).

    Ne fait aucun envoi réel : renvoie juste le texte prêt à envoyer.
    reservation : dict tel que renvoyé par creer_reservation /
    annuler_reservation (ou un élément de lister_reservations).
    """
    chambre = _chambre_par_numero(reservation["chambre_numero"])
    services = reservation.get("services") or []
    lignes_services = (
        "\n".join(f"  - {s} : {SERVICES.get(s, 0)} €" for s in services)
        if services
        else "  (aucun service supplémentaire)"
    )
    objet = (
        f"Confirmation de votre réservation {reservation['id']} — "
        f"du {reservation['arrivee']} au {reservation['depart']}"
    )
    corps = (
        f"Bonjour {reservation['client']},\n"
        f"\n"
        f"Nous avons le plaisir de confirmer votre réservation "
        f"{reservation['id']} :\n"
        f"\n"
        f"  Chambre {reservation['chambre_numero']} "
        f"({chambre['type']}, {chambre['prix_nuit']} €/nuit)\n"
        f"  Arrivée : {reservation['arrivee']}\n"
        f"  Départ : {reservation['depart']} "
        f"({reservation['nuits']} nuit(s))\n"
        f"  Nombre de personnes : {reservation['nb_personnes']}\n"
        f"  Services :\n"
        f"{lignes_services}\n"
        f"\n"
        f"Montant total : {reservation['total']} €\n"
        f"\n"
        f"Nous vous attendons avec plaisir. "
        f"Pour toute modification, répondez simplement à ce mail.\n"
        f"\n"
        f"Cordialement,\n"
        f"La réception de l'hôtel"
    )
    return {
        "destinataire": reservation.get("email") or reservation["client"],
        "objet": objet,
        "corps": corps,
    }


# ---------------------------------------------------------------------------
# Outils de l'agent : Django quand un JWT est fourni, données en mémoire
# sinon (endpoints /hotel/* sans auth, compatibilité historique).
# ---------------------------------------------------------------------------


def agent_verifier_disponibilites(jwt, arrivee, depart, type_chambre=None):
    """Chambres libres sur [arrivee, depart[ : Django si jwt, mémoire sinon."""
    if jwt:
        return {
            "arrivee": arrivee,
            "depart": depart,
            "chambres_disponibles": _django.disponibilites(jwt, arrivee, depart, type_chambre),
        }
    return verifier_disponibilite(arrivee, depart, type_chambre=type_chambre)


def agent_lister_chambres(jwt):
    """Toutes les chambres : Django si jwt, mémoire sinon."""
    if jwt:
        return {"chambres": _django.lister_chambres(jwt)}
    return {"chambres": [dict(c) for c in CHAMBRES]}


def agent_lister_reservations(jwt, statut=None):
    """Réservations (filtre statut optionnel) : Django si jwt, mémoire sinon."""
    if jwt:
        return {"reservations": _django.lister_reservations(jwt, statut)}
    return {"reservations": lister_reservations(statut)}


def agent_lister_clients(jwt):
    """Clients : Django si jwt, sinon clients distincts des réservations en mémoire."""
    if jwt:
        return {"clients": _django.lister_clients(jwt)}
    vus = {}
    for resa in RESERVATIONS:
        vus.setdefault(resa["client"], {"nom": resa["client"], "email": resa.get("email")})
    return {"clients": list(vus.values())}


def agent_creer_reservation(jwt, client, chambre_numero, arrivee, depart, nb_personnes, services=None):
    """Crée une réservation confirmée.

    Avec jwt : client = nom (« Sophie Martin ») ou id Django, chambre_numero
    = numéro (« 102 ») ou id Django — résolus via Django avant l'appel.
    Le total est calculé par Django (nuits × prix/nuit + services).
    Sans jwt : création en mémoire (même signature qu'avant).
    """
    if jwt:
        client_id = _django.resoudre_client(jwt, client)
        chambre_id = _django.resoudre_chambre(jwt, chambre_numero)
        resa = _django.creer_reservation(
            jwt, client_id, chambre_id, arrivee, depart, nb_personnes,
            services_noms=services,
        )
        resa = dict(resa)
        resa["client_nom"] = resa.get("client_nom") or str(client)
        resa["chambre_numero"] = resa.get("chambre_numero") or str(chambre_numero)
        return resa
    return creer_reservation(
        client, chambre_numero, arrivee, depart, nb_personnes, services=services
    )


def agent_annuler_reservation(jwt, reservation_id):
    """Annule une réservation.

    Avec jwt : reservation_id = id numérique Django (obtenu via
    lister_reservations). Sans jwt : id en mémoire (« RES-2026-0001 »).
    """
    if jwt:
        if str(reservation_id).strip().isdigit():
            return _django.annuler_reservation(jwt, int(reservation_id))
        raise ValueError(
            "identifiant de réservation invalide : avec les données Django, "
            "utilisez l'id numérique (ex. 6), obtenu via lister_reservations"
        )
    return annuler_reservation(reservation_id)


def agent_preparer_mail_confirmation(jwt, reservation_id):
    """Texte du mail de confirmation (objet + corps, sans envoi réel).

    Avec jwt : construit depuis la réservation Django (id numérique).
    Sans jwt : depuis la réservation en mémoire.
    """
    if jwt:
        if not str(reservation_id).strip().isdigit():
            raise ValueError(
                "identifiant de réservation invalide : avec les données Django, "
                "utilisez l'id numérique (ex. 6), obtenu via lister_reservations"
            )
        return _django.mail_confirmation(jwt, int(reservation_id))
    return preparer_mail_confirmation(_reservation_par_id(reservation_id))
