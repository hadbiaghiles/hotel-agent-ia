"""Client HTTP vers l'API Django (backend-django, port 8000).

Source de vérité métier : chambres, clients, réservations et services
viennent de Django, jamais de données en dur ici.

- URL de base : env DJANGO_API_URL, défaut http://localhost:8000.
- Chaque fonction prend le JWT de l'utilisateur en paramètre : jamais
  de token en dur, jamais de compte de service avec mot de passe en dur.
  Sans JWT, les fonctions lèvent DjangoAPIError(401).
- Les erreurs Django sont remontées telles quelles via DjangoAPIError
  (status HTTP + détail) : 400 chevauchement, 403 Reader qui écrit,
  401 sans token, 404 introuvable.
"""

from __future__ import annotations

import json
import os
import re
import unicodedata
from typing import Any

import httpx

# Prix des services optionnels (catalogue en mémoire de tools.py).
# Utilisés uniquement pour créer les lignes Service rattachées à une
# réservation Django (POST /api/services/) : Django recalcule ensuite
# le total (nuits × prix/nuit + services).
_SERVICE_PRICES: dict[str, float] = {
    "petit-dejeuner": 12,
    "parking": 8,  # même prix que le seed Django (hotel/management/commands/seed_demo.py)
    "spa": 25,
    "menage": 15,
}


def normaliser_service(nom: str) -> str:
    """« Petit-déjeuner », « petit dejeuner »… -> « petit-dejeuner » (clé du catalogue)."""
    sans_accents = unicodedata.normalize("NFKD", str(nom)).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", "-", sans_accents.lower()).strip("-")


class DjangoAPIError(Exception):
    """Erreur de l'API Django : statut HTTP + détail lisible."""

    def __init__(self, status: int, detail: str):
        self.status = status
        self.detail = detail
        super().__init__(f"Django [{status}] : {detail}")


def _base_url() -> str:
    return os.getenv("DJANGO_API_URL", "http://localhost:8000").rstrip("/") or "http://localhost:8000"


def _headers(jwt: str | None) -> dict[str, str]:
    if not jwt:
        raise DjangoAPIError(
            401,
            "authentification requise : aucun token JWT fourni "
            "(connectez-vous pour utiliser les données de l'hôtel)",
        )
    return {"Authorization": f"Bearer {jwt}", "Content-Type": "application/json"}


def _detail_from_response(resp: httpx.Response) -> str:
    """Extrait un message lisible d'une réponse d'erreur DRF."""
    try:
        data = resp.json()
    except ValueError:
        return resp.text.strip() or f"erreur HTTP {resp.status_code}"
    if isinstance(data, dict):
        if isinstance(data.get("detail"), str):
            return data["detail"]
        # Erreurs de validation DRF : {"champ": ["msg"], ...}
        parts = []
        for champ, erreurs in data.items():
            if isinstance(erreurs, list):
                parts.append(f"{champ} : {'; '.join(str(e) for e in erreurs)}")
            else:
                parts.append(f"{champ} : {erreurs}")
        if parts:
            return "; ".join(parts)
        return json.dumps(data, ensure_ascii=False)
    return str(data)


def _request(
    method: str,
    path: str,
    jwt: str | None,
    params: dict[str, Any] | None = None,
    json_body: dict[str, Any] | None = None,
) -> Any:
    """Un appel HTTP vers Django ; lève DjangoAPIError en cas d'échec."""
    try:
        with httpx.Client(base_url=_base_url(), timeout=15.0, trust_env=False) as client:
            resp = client.request(
                method, path, headers=_headers(jwt), params=params, json=json_body
            )
    except httpx.HTTPError as exc:
        raise DjangoAPIError(502, f"API Django injoignable ({exc})") from exc
    if resp.status_code >= 400:
        raise DjangoAPIError(resp.status_code, _detail_from_response(resp))
    if not resp.content:
        return None
    return resp.json()


def _get_all(path: str, jwt: str | None, params: dict[str, Any] | None = None) -> list[dict]:
    """GET paginé (DRF) : suit les pages jusqu'à épuisement.

    Attention : ``params={}`` EFFACE la query string d'une URL (httpx
    remplace ``?page=2`` par rien), ce qui faisait redemander la page 1
    indéfiniment dès qu'il y avait plus de 20 éléments (PAGE_SIZE DRF).
    On passe donc ``params=None`` quand il n'y a rien à ajouter, et on
    garde un garde-fou (pages déjà vues, 100 pages max).
    """
    items: list[dict] = []
    url: str | None = path
    query: dict[str, Any] | None = dict(params) if params else None
    vues: set[str] = set()
    while url and url not in vues and len(vues) < 100:
        vues.add(url)
        data = _request("GET", url, jwt, params=query)
        query = None  # les pages suivantes portent déjà leurs paramètres
        if isinstance(data, dict) and "results" in data:
            items.extend(data["results"])
            url = data.get("next")
            # « next » est une URL absolue : on retire la base pour rester
            # sur le même client httpx (base_url).
            if url and url.startswith(_base_url()):
                url = url[len(_base_url()):]
        elif isinstance(data, list):
            items.extend(data)
            url = None
        else:
            url = None
    return items


# ---------------------------------------------------------------------------
# Lecture
# ---------------------------------------------------------------------------

def lister_chambres(jwt: str | None) -> list[dict]:
    """Toutes les chambres Django (id, numero, type, capacite, prix_nuit, statut)."""
    return _get_all("/api/chambres/", jwt)


def disponibilites(
    jwt: str | None,
    arrivee: str,
    depart: str,
    type_chambre: str | None = None,
) -> list[dict]:
    """Chambres libres sur [arrivee, depart[ (GET /api/chambres/disponibles/).

    Django exclut déjà les chambres au statut « occupee » ou
    « maintenance » et celles qui ont une réservation confirmée
    chevauchante. Renvoie la liste des chambres (même forme que
    lister_chambres).
    """
    params: dict[str, Any] = {"arrivee": arrivee, "depart": depart}
    if type_chambre:
        params["type"] = type_chambre
    return _get_all("/api/chambres/disponibles/", jwt, params=params)


def lister_reservations(jwt: str | None, statut: str | None = None) -> list[dict]:
    """Réservations Django, filtrées par statut si précisé
    (confirmee, annulee, terminee)."""
    params: dict[str, Any] = {}
    if statut:
        params["statut"] = statut
    return _get_all("/api/reservations/", jwt, params=params)


def lister_clients(jwt: str | None) -> list[dict]:
    """Tous les clients Django (id, nom, email, telephone)."""
    return _get_all("/api/clients/", jwt)


def get_reservation(jwt: str | None, reservation_id: int) -> dict:
    """Une réservation Django par son id numérique."""
    return _request("GET", f"/api/reservations/{reservation_id}/", jwt)


# ---------------------------------------------------------------------------
# Résolution nom / numéro -> id Django
# ---------------------------------------------------------------------------

def creer_client(jwt: str | None, nom: str) -> dict:
    """Crée un nouveau client dans Django (POST /api/clients/).

    L'email est obligatoire et unique côté Django : on génère un email
    provisoire à partir du nom (ex. « Hadbi Aghiles » ->
    hadbi.aghiles@client.hotel), avec un suffixe -2, -3… en cas de
    collision. L'email provisoire est à compléter plus tard dans
    l'interface, il ne bloque jamais une réservation.
    """
    nom = str(nom).strip()
    base = unicodedata.normalize("NFKD", nom).encode("ascii", "ignore").decode("ascii")
    base = re.sub(r"[^a-z0-9]+", ".", base.lower()).strip(".") or "client"
    for suffixe in ["", "-2", "-3", "-4", "-5"]:
        email = f"{base}{suffixe}@client.hotel"
        try:
            return _request(
                "POST", "/api/clients/", jwt,
                json_body={"nom": nom, "email": email, "telephone": ""},
            )
        except DjangoAPIError as exc:
            if exc.status == 400 and "email" in exc.detail.lower():
                continue
            raise
    raise DjangoAPIError(400, f"impossible de créer le client « {nom} » (email déjà utilisé)")


def resoudre_client(jwt: str | None, client: str | int) -> int:
    """Nom de client (« Sophie Martin ») ou id -> id Django du client.

    Si le client n'existe pas encore, il est créé automatiquement
    (nouveau client d'hôtel : on l'enregistre à la réception, on ne
    refuse pas la réservation). Lève ValueError seulement si le nom
    est ambigu (plusieurs clients correspondent).
    """
    if isinstance(client, int) or str(client).strip().isdigit():
        return int(client)
    nom = str(client).strip()
    clients = lister_clients(jwt)
    exacts = [c for c in clients if c.get("nom", "").strip().lower() == nom.lower()]
    if len(exacts) == 1:
        return int(exacts[0]["id"])
    partiels = [c for c in clients if nom.lower() in c.get("nom", "").lower()]
    if len(partiels) == 1:
        return int(partiels[0]["id"])
    if len(partiels) > 1:
        noms = ", ".join(c["nom"] for c in partiels)
        raise ValueError(f"plusieurs clients correspondent à « {nom} » : {noms} — précisez le nom complet")
    nouveau = creer_client(jwt, nom)
    return int(nouveau["id"])


def resoudre_chambre(jwt: str | None, chambre: str | int) -> int:
    """Numéro de chambre (« 102 ») ou id -> id Django de la chambre.

    Lève ValueError si la chambre est introuvable.
    """
    chambres = lister_chambres(jwt)
    texte = str(chambre).strip()
    for c in chambres:
        if str(c.get("numero")) == texte:
            return int(c["id"])
    if texte.isdigit():
        for c in chambres:
            if int(c["id"]) == int(texte):
                return int(c["id"])
    numeros = ", ".join(str(c["numero"]) for c in chambres)
    raise ValueError(f"chambre « {chambre} » introuvable (chambres : {numeros})")


# ---------------------------------------------------------------------------
# Écriture (Admin uniquement côté Django : Reader -> 403)
# ---------------------------------------------------------------------------

def creer_reservation(
    jwt: str | None,
    client_id: int,
    chambre_id: int,
    arrivee: str,
    depart: str,
    nb_personnes: int,
    services_noms: list[str] | None = None,
) -> dict:
    """Crée une réservation confirmée (POST /api/reservations/).

    client_id / chambre_id : ids Django (voir resoudre_client /
    resoudre_chambre pour convertir un nom ou un numéro).
    Le total est calculé par Django (nuits × prix/nuit + services).
    services_noms : noms parmi petit-dejeuner, parking, spa, menage —
    chaque service est créé ensuite via POST /api/services/ rattaché
    à la réservation, ce qui met à jour le total côté Django.
    """
    services = [normaliser_service(s) for s in (services_noms or [])]
    inconnus = [s for s in services if s not in _SERVICE_PRICES]
    if inconnus:
        raise ValueError(
            f"service(s) inconnu(s) : {', '.join(inconnus)} "
            f"(services possibles : {', '.join(_SERVICE_PRICES)})"
        )
    resa = _request(
        "POST",
        "/api/reservations/",
        jwt,
        json_body={
            "client": client_id,
            "chambre": chambre_id,
            "date_arrivee": arrivee,
            "date_depart": depart,
            "nb_personnes": nb_personnes,
        },
    )
    resa_id = resa["id"]
    for nom_service in services:
        try:
            _request(
                "POST",
                "/api/services/",
                jwt,
                json_body={
                    "nom": nom_service,
                    "prix": _SERVICE_PRICES[nom_service],
                    "description": "",
                    "reservation": resa_id,
                },
            )
        except DjangoAPIError as exc:
            raise DjangoAPIError(
                exc.status,
                f"réservation {resa_id} créée, mais le service "
                f"« {nom_service} » n'a pas pu être ajouté : {exc.detail}",
            ) from exc
    # Relecture : le total inclut désormais les services.
    return get_reservation(jwt, resa_id)


def annuler_reservation(jwt: str | None, reservation_id: int) -> dict:
    """Passe une réservation au statut « annulee »
    (PATCH /api/reservations/{id}/)."""
    return _request(
        "PATCH",
        f"/api/reservations/{reservation_id}/",
        jwt,
        json_body={"statut": "annulee"},
    )


def mail_confirmation(jwt: str | None, reservation_id: int) -> dict:
    """Texte du mail de confirmation (objet + corps), construit depuis
    la réservation Django. Ne fait aucun envoi réel."""
    resa = get_reservation(jwt, reservation_id)
    chambre = _request("GET", f"/api/chambres/{resa['chambre']}/", jwt)
    client = _request("GET", f"/api/clients/{resa['client']}/", jwt)
    try:
        services = _get_all("/api/services/", jwt, params={"reservation": reservation_id})
    except DjangoAPIError:
        services = []
    lignes_services = (
        "\n".join(f"  - {s.get('nom')} : {s.get('prix')} €" for s in services)
        if services
        else "  (aucun service supplémentaire)"
    )
    objet = (
        f"Confirmation de votre réservation #{resa['id']} — "
        f"du {resa['date_arrivee']} au {resa['date_depart']}"
    )
    corps = (
        f"Bonjour {client.get('nom')},\n"
        f"\n"
        f"Nous avons le plaisir de confirmer votre réservation #{resa['id']} :\n"
        f"\n"
        f"  Chambre {chambre.get('numero')} "
        f"({chambre.get('type')}, {chambre.get('prix_nuit')} €/nuit)\n"
        f"  Arrivée : {resa['date_arrivee']}\n"
        f"  Départ : {resa['date_depart']} ({resa.get('nb_nuits', '?')} nuit(s))\n"
        f"  Nombre de personnes : {resa['nb_personnes']}\n"
        f"  Services :\n"
        f"{lignes_services}\n"
        f"\n"
        f"Montant total : {resa['total']} €\n"
        f"\n"
        f"Nous vous attendons avec plaisir. "
        f"Pour toute modification, répondez simplement à ce mail.\n"
        f"\n"
        f"Cordialement,\n"
        f"La réception de l'hôtel"
    )
    return {
        "destinataire": client.get("email") or client.get("nom"),
        "objet": objet,
        "corps": corps,
    }
