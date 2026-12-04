# Backend principal — Django (TP agent IA)

Backend principal en **Django 5 + Django REST Framework**, point de passage
obligatoire entre le frontend Next.js et le microservice FastAPI + LangGraph.

## Architecture

```
Navigateur / frontend Next.js  (http://localhost:3000)
        │  JWT (Authorization: Bearer <access>)
        ▼
Django REST Framework — ce backend  (http://localhost:8000)
  ├─ API métier : /api/chambres/, /api/clients/, /api/reservations/, ...
  ├─ Auth JWT : /api/auth/token/, /api/auth/token/refresh/
  └─ Proxy BFF : /api/agent/chat/, /api/agent/chat/stream/ (SSE), /api/agent/health/
        │  httpx, timeout 30 s ; /api/agent/chat/stream/ relaie le flux
        │  SSE FastAPI chunk par chunk (httpx.stream, jamais de buffer complet)
        ▼
Microservice FastAPI + LangGraph  (http://localhost:8001)
  └─ /agent/chat, /agent/chat/stream (SSE), /agent/health
```

**Streaming : implémenté.** `/api/agent/chat/stream/` (JWT requis) relaie
le flux SSE de FastAPI `/agent/chat/stream` chunk par chunk avec
`httpx.stream` (timeout 120 s) : le JWT de l'utilisateur est transmis à
FastAPI dans le champ `jwt` du JSON, pour les outils qui appellent Django.
FastAPI down → 502 propre. `/api/agent/chat/` reste non-streaming
(réponse complète attendue puis renvoyée).

## Installation

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # puis adapter SECRET_KEY / DEBUG si besoin
```

Python 3.12, Django 5.1.4, DRF 3.15.2, simplejwt 5.3.1,
django-cors-headers 4.6.0, httpx 0.28.1, django-filter 24.3.

## Lancer

```bash
python manage.py migrate
python manage.py seed_demo
python manage.py runserver 8000
# → http://localhost:8000/api/chambres/
```

Base SQLite par défaut (`db.sqlite3`). `SECRET_KEY` et `DEBUG` via variables
d'environnement (voir `.env.example`). CORS autorisé pour `http://localhost:3000`.

## Comptes démo (locaux uniquement, à changer)

| Compte | Mot de passe | Groupe | Droits |
|--------|--------------|--------|--------|
| `admin` | `admin123` | Admin (+ superuser) | lire, ajouter, modifier, supprimer |
| `reader` | `reader123` | Reader | lecture seule (GET) |

Créés par `seed_demo`. Ne jamais utiliser ces mots de passe en production.

## Permissions

`hotel/permissions.py` — `IsAdminOrReadOnly` (basée sur les groupes) :
- GET / HEAD / OPTIONS : tout utilisateur authentifié.
- POST / PUT / PATCH / DELETE : groupe **Admin** (ou superuser) uniquement.
  Un Reader reçoit **403 Forbidden**.

## Modèles

| Modèle | Champs principaux |
|--------|-------------------|
| **Chambre** | `numero` (unique), `type` (Standard / Deluxe / Suite / Familiale), `capacite`, `prix_nuit` (€), `statut` (libre / occupee / maintenance) |
| **Client** | `nom`, `email` (unique), `telephone` |
| **Reservation** | `client` (FK), `chambre` (FK), `date_arrivee`, `date_depart`, `statut` (confirmee / annulee / terminee), `nb_personnes`, `total` (calculé, lecture seule) |
| **Paiement** | `reservation` (FK), `montant` (€), `methode` (carte / especes / virement), `statut` (paye / en_attente / rembourse), `date_paiement` |
| **Service** | `nom`, `prix` (€), `description`, `reservation` (FK nullable : service au catalogue sans réservation) |

## Règles métier

- **Dates** : `date_depart` doit être après `date_arrivee` (sinon 400).
- **Total** : `total = nuits × prix_nuit + somme des services` de la réservation.
  Calculé et stocké à chaque sauvegarde de la réservation ; ajouter ou
  supprimer un service recalcule le total automatiquement.
- **Pas de double réservation** : une chambre ne peut pas avoir deux
  réservations **confirmées** qui se chevauchent (sinon 400, message en
  français). Une réservation annulée ou terminée ne bloque pas les dates.
- **Capacité** : `nb_personnes` ne doit pas dépasser la `capacite` de la chambre.
- **Paiement** : `montant` doit être supérieur à 0.
- Le `statut` d'une chambre est géré manuellement (il ne change pas tout seul
  quand on crée une réservation) ; la disponibilité par dates se calcule via
  l'endpoint `/api/chambres/disponibles/` ci-dessous.

## Endpoints principaux

| Méthode | URL | Auth | Description |
|---------|-----|------|-------------|
| POST | `/api/auth/token/` | — | Obtenir JWT (`{"username","password"}` → `access`, `refresh`) |
| POST | `/api/auth/token/refresh/` | — | Renouveler l'access (`{"refresh": ...}`) |
| GET/POST | `/api/chambres/` | JWT | Liste (paginée, 20/page) / création (Admin) |
| GET | `/api/chambres/?type=Suite&statut=libre` | JWT | Filtres par type et statut |
| GET | `/api/chambres/disponibles/?arrivee=2026-03-10&depart=2026-03-13[&type=Standard]` | JWT | Chambres libres sur la période (sans réservation confirmée chevauchante) |
| GET/POST | `/api/clients/?search=martin` | JWT | CRUD clients, recherche par nom / email |
| GET/POST | `/api/reservations/?statut=confirmee&arrivee=2026-03-01&depart=2026-04-01` | JWT | CRUD réservations, filtres par statut et par dates |
| GET/POST | `/api/paiements/`, `/api/services/` | JWT | CRUD paiements et services |
| POST | `/api/agent/chat/` | JWT | Proxy vers FastAPI `/agent/chat` |
| POST | `/api/agent/chat/stream/` | JWT | Proxy streaming SSE vers FastAPI `/agent/chat/stream` (JWT transmis à FastAPI) |
| GET | `/api/agent/health/` | JWT | Proxy vers FastAPI `/agent/health` |

Pagination : `?page=2`. Recherche : `?search=...`. Tri : `?ordering=prix_nuit`
ou `?ordering=-date_arrivee`.

## Exemples curl

```bash
# 1. Token admin
curl -s -X POST http://localhost:8000/api/auth/token/ \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"admin123"}'
# → {"access":"...","refresh":"..."}

# 2. Lister les chambres (remplacer $TOKEN par l'access)
curl -s http://localhost:8000/api/chambres/ -H "Authorization: Bearer $TOKEN"

# 3. Chambres disponibles du 10 au 13 mars 2026
curl -s "http://localhost:8000/api/chambres/disponibles/?arrivee=2026-03-10&depart=2026-03-13" \
  -H "Authorization: Bearer $TOKEN"

# 4. Créer une réservation en Admin (201, total calculé)
#    Chambre 102 : Standard, 75 €/nuit → 2 nuits = 150.00 €
curl -s -X POST http://localhost:8000/api/reservations/ \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"client":1,"chambre":2,"date_arrivee":"2026-07-10","date_depart":"2026-07-12","nb_personnes":2}'
# → {... "total":"150.00", "nb_nuits":2, "statut":"confirmee"}

# 5. Même POST en Reader → 403 Forbidden
curl -s -X POST http://localhost:8000/api/chambres/ \
  -H "Authorization: Bearer $TOKEN_READER" -H "Content-Type: application/json" \
  -d '{"numero":"999","type":"Standard","capacite":2,"prix_nuit":"60.00","statut":"libre"}'

# 6. Réservation chevauchante sur une chambre déjà réservée → 400
curl -s -X POST http://localhost:8000/api/reservations/ \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"client":1,"chambre":1,"date_arrivee":"2026-03-11","date_depart":"2026-03-12","nb_personnes":1}'

# 7. Agent (FastAPI doit tourner sur le port 8001, sinon 502 propre)
curl -s -X POST http://localhost:8000/api/agent/chat/ \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"message":"Quelles chambres sont disponibles en mars ?"}'

# 7b. Agent en streaming SSE (tokens au fur et à mesure, puis {"type":"done"})
curl -s -N -X POST http://localhost:8000/api/agent/chat/stream/ \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"message":"Quelles chambres sont disponibles en mars ?"}'
# Sans token → 401 ; FastAPI down → 502 propre.

# 8. Health de l'agent
curl -s http://localhost:8000/api/agent/health/ -H "Authorization: Bearer $TOKEN"
```

## Données démo (`seed_demo`, idempotent)

8 chambres (Standard 65–75 €, Deluxe 120–135 €, Suite 220–250 €,
Familiale 150–180 € ; une occupée, une en maintenance), 5 clients,
5 réservations en 2026 (confirmées, une terminée, une **annulée** qui
chevauche une confirmée pour tester la règle), 4 paiements et 6 services
(petit-déjeuner 12 €, parking 8 €, spa 25 €, dîner gastronomique 45 €,
navette aéroport 15 €). Relancer `seed_demo` ne duplique rien.

## Ce qui manque / limites connues

- Pas d'inscription publique (`/api/auth/register/`) : les comptes sont créés
  par `seed_demo` ou via l'admin Django (`/admin/`).
- Base SQLite locale : à remplacer par PostgreSQL en production.
- `SECRET_KEY` par défaut dans `.env.example` : valeur de dev uniquement.
