# TP — Agent IA pour applications métier (CRM / ERP)

Projet complet en français : un agent IA capable d'agir dans une application
métier — ici un **hôtel** (chambres, clients, réservations, paiements,
services) — avec frontend Next.js, microservice FastAPI + LangGraph, et
backend principal Django REST Framework.

## Aperçu du site

Interface sombre et moderne, avec les vraies photos des chambres.

![Tableau de bord](docs/screenshots/dashboard-sombre.png)
*Tableau de bord — occupation, revenus, dernières réservations.*

![Chambres](docs/screenshots/chambres-sombre.png)
*Page Chambres — les 8 chambres avec leurs vraies photos.*

## Les chambres

Chaque chambre a sa vraie photo (hôtels en France : Paris, Boulogne-sur-Mer,
La Rochelle...), stockée dans `frontend/public/chambres/` et servie par
Django via le champ `photo_url` du modèle `Chambre`.

| Photo | Chambre | Type | Capacité | Prix / nuit |
|-------|---------|------|----------|-------------|
| <img src="frontend/public/chambres/101.jpg" width="200"> | 101 | Standard | 2 pers. | 65 € |
| <img src="frontend/public/chambres/102.jpg" width="200"> | 102 | Standard | 2 pers. | 75 € |
| <img src="frontend/public/chambres/201.webp" width="200"> | 201 | Deluxe | 2 pers. | 120 € |
| <img src="frontend/public/chambres/202.webp" width="200"> | 202 | Deluxe | 3 pers. | 135 € |
| <img src="frontend/public/chambres/301.jpg" width="200"> | 301 | Suite | 2 pers. | 220 € |
| <img src="frontend/public/chambres/302.webp" width="200"> | 302 | Suite | 4 pers. | 250 € |
| <img src="frontend/public/chambres/401.jpg" width="200"> | 401 | Familiale | 4 pers. | 180 € |
| <img src="frontend/public/chambres/402.png" width="200"> | 402 | Familiale | 5 pers. | 150 € |

## Architecture

```
Next.js (port 3000) ──→ Django REST Framework (port 8000)
                              │  JWT, groupes Admin / Reader
                              └──→ FastAPI + LangGraph (port 8001)
                                        │  LiteLLM / Groq
                                        └──→ LLM
Next.js ──→ FastAPI (compteur, étape intermédiaire du TP, BFF /api/counter)
```

- **Étape BFF intermédiaire** : le compteur Next.js → FastAPI direct existe
  encore (`frontend/src/app/api/counter`), utile pour tester la
  communication frontend ↔ FastAPI.
- **Architecture finale** : Next.js → Django → FastAPI + LangGraph.
  Django est le point de passage obligatoire : il centralise
  l'authentification JWT et contrôle les autorisations avant de relayer
  vers l'agent.

## Arborescence

```
tp-agent-ia/
├── README.md                  # ce fichier
├── frontend/                  # Next.js 15, TypeScript, App Router, Tailwind, shadcn/ui, Recharts, CopilotKit
├── ai-service/                # FastAPI + LangGraph (START → LLM → END, sans create_agent)
└── backend-django/            # Django 5 + DRF, app Hôtel, JWT, Admin/Reader, proxy BFF
```

Chaque dossier a son propre README avec les commandes détaillées.

## Prérequis (important)

- **Python 3.12 exactement** (pas 3.13 ni 3.14) : avec Python 3.14,
  `pydantic-core` n'a pas de version précompilée pour Windows et
  l'installation échoue en essayant de compiler Rust. Vérifier avec
  `py -3.12 --version` (Windows) ou `python3 --version` (Linux/Mac).
- **Node.js 20+** pour le frontend.
- **Au moins 3 Go libres sur le disque C:** (Windows) : les environnements
  virtuels, `node_modules` et les téléchargements pip en ont besoin.
  Vérifier avec `Get-PSDrive C` dans PowerShell.

## Lancer les 3 services

Terminal 1 — microservice IA :
```bash
cd ai-service
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # puis mettez votre GROQ_API_KEY dans .env
uvicorn main:app --reload --port 8001
```

Terminal 2 — Django :
```bash
cd backend-django
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo   # crée Admin/Reader + données d'exemple
python manage.py runserver 8000
```
Comptes démo (locaux, à changer) : `admin` / `admin123` (Admin),
`reader` / `reader123` (Reader, lecture seule).

Terminal 3 — frontend :
```bash
cd frontend
npm install
npm run dev   # http://localhost:3000
```

## Vérifications rapides

```bash
curl http://localhost:8001/health
curl http://localhost:8001/counter
curl -X POST http://localhost:8001/counter/increment
curl http://localhost:8000/api/chambres/        # 401 sans token
curl "http://localhost:8000/api/chambres/disponibles/?arrivee=2026-12-10&depart=2026-12-13"  # 401 sans token
curl http://localhost:8000/api/reservations/    # 401 sans token
# token admin :
curl -X POST http://localhost:8000/api/auth/token/ \
  -H 'Content-Type: application/json' \
  -d '{"username":"admin","password":"admin123"}'
```

## Clé Groq (agent IA)

Sans `GROQ_API_KEY`, l'agent répond proprement en HTTP 503
« clé GROQ_API_KEY manquante, ajoutez-la dans .env » et le reste
(compteur, Django, frontend) continue de fonctionner.
Mettez la clé dans `ai-service/.env` (jamais dans git) :
```
GROQ_API_KEY=votre_clé
LLM_MODEL=groq/qwen/qwen3.8-27b
```
Le modèle est configurable via `LLM_MODEL` (LiteLLM).

## Ce qui est implémenté (tout le TP)

- **Agent branché aux vraies données Django** : graphe LangGraph
  `START → LLM → tools → LLM → END` (sans `create_agent`). Le LLM
  appelle des outils qui lisent/écrivent Django via son API, avec le
  JWT de l'utilisateur : disponibilités, chambres, réservations,
  clients, création/annulation de réservation, mail de confirmation.
  Un Reader qui demande une création reçoit 403 et l'agent l'explique.
  Voir `ai-service/django_client.py` et `ai-service/agent.py`.
- **Streaming de bout en bout** : FastAPI `POST /agent/chat/stream`
  (SSE : events `token` / `tool` / `done` / `error`), Django
  `POST /api/agent/chat/stream/` qui relaie en streaming réel
  (`StreamingHttpResponse`, httpx.stream), BFF Next.js
  `/api/copilotkit` (`{stream: true}`) et ChatPanel qui affiche les
  tokens au fur et à mesure. Endpoint AG-UI minimal
  `POST /copilotkit/ag-ui` (RUN_STARTED → TEXT_MESSAGE_* →
  RUN_FINISHED, client `HttpAgent` vérifié). Le proxy non-streaming
  `/api/agent/chat/` existe toujours pour les appels simples.
- **Frontend 100 % live** : vrai login JWT (Admin/Reader) via
  `/api/django/auth/login`, routes BFF `/api/django/[...path]` vers
  Django, pages Chambres/Réservations/Clients et Dashboard alimentés
  par l'API (8 chambres, 6 clients, 7 réservations, revenus totaux
  2 562 €). Plus aucune donnée statique dans `src/lib/data.ts`
  (types + helpers de formatage seulement).
- **Limite Groq (tier gratuit)** : le modèle est plafonné à 512
  tokens en sortie par appel (`LLM_MAX_TOKENS` dans `.env`) car le
  tier gratuit limite à 1000 OTPM ; sans ce plafond Groq rejette les
  requêtes en 429. Les réponses de l'agent restent courtes par design.

## Limites connues (honnêtes)

- **Base de données** : SQLite locale pour Django (PostgreSQL en prod).
- **Tests automatisés** : vérification par `curl` et builds, pas de
  suite de tests unitaires complète (`hotel/tests.py` vide).
- **Git** : dépôt public https://github.com/hadbiaghiles/hotel-agent-ia.
- **CopilotKit React** : le provider React CopilotKit
  (`<CopilotKit runtimeUrl>` / `useCopilotChat`) n'est pas branché
  dans l'app — le chat utilise le panneau `ChatPanel` (SSE) et le
  runtime AG-UI côté serveur est vérifié par client `HttpAgent`.

## Sécurité

Ne jamais publier de clé API, mot de passe ou secret. `.env` est dans
`.gitignore` partout ; seuls des `.env.example` sans valeurs sont versionnés.
