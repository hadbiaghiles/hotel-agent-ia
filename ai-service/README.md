# ai-service — Microservice IA (TP)

Microservice FastAPI + agent LangGraph (LiteLLM / Groq) pour un
**hôtel** : l'agent est un réceptionniste qui vérifie les
disponibilités, crée et annule des réservations, et prépare des mails
de confirmation. Réponses de l'agent en français.

## Installation

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # puis mettre votre clé GROQ_API_KEY dans .env
```

## Lancement

```bash
uvicorn main:app --reload --port 8001
```

Service sur http://localhost:8001 — documentation interactive :
http://localhost:8001/docs

## Endpoints

| Méthode | Route | Description |
| --- | --- | --- |
| GET | `/health` | État du service |
| GET | `/counter` | Valeur actuelle du compteur |
| POST | `/counter/increment` | Compteur +1 (corps optionnel `{"step": 1}`) |
| POST | `/counter/decrement` | Compteur −1 (corps optionnel `{"step": 1}`) |
| POST | `/counter/reset` | Compteur remis à zéro |
| POST | `/agent/chat` | Question à l'agent `{"message": "...", "history": [...]}` |
| POST | `/agent/chat/stream` | Question à l'agent, réponse en SSE (tokens au fur et à mesure) |
| GET | `/agent/health` | État de l'agent (modèle, clé configurée ?) |
| POST | `/copilotkit` | Relais simple CopilotKit (voir ci-dessous) |
| POST | `/copilotkit/stream` | Alias streaming SSE du relais CopilotKit |
| POST | `/copilotkit/ag-ui` | Serveur AG-UI minimal (HttpAgent @ag-ui/client, voir ci-dessous) |
| POST | `/api/copilotkit` | Alias de `/copilotkit` |
| GET | `/hotel/chambres` | Les 8 chambres + services en option |
| GET | `/hotel/disponibilites?arrivee=&depart=[&type=]` | Chambres libres sur les dates |
| GET | `/hotel/reservations[?statut=]` | Liste des réservations |
| POST | `/hotel/reservations` | Créer une réservation (201) |
| POST | `/hotel/reservations/{id}/annuler` | Annuler une réservation |
| GET | `/hotel/reservations/{id}/mail-confirmation` | Texte du mail de confirmation |

## Exemples curl

```bash
curl http://localhost:8001/health
curl http://localhost:8001/counter
curl -X POST http://localhost:8001/counter/increment
curl -X POST http://localhost:8001/counter/decrement
curl -X POST http://localhost:8001/counter/reset

curl -X POST http://localhost:8001/agent/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "Bonjour, que peux-tu faire ?"}'

# Streaming SSE (tokens au fur et à mesure, puis {"type":"done",...})
curl -N -X POST http://localhost:8001/agent/chat/stream \
  -H "Content-Type: application/json" \
  -d '{"message": "Bonjour, que peux-tu faire ?"}'

curl http://localhost:8001/agent/health

curl -X POST http://localhost:8001/copilotkit \
  -H "Content-Type: application/json" \
  -d '{"message": "Bonjour"}'

# Hôtel (fonctionne sans clé LLM — données en mémoire)
curl "http://localhost:8001/hotel/disponibilites?arrivee=2026-12-20&depart=2026-12-23"
curl "http://localhost:8001/hotel/disponibilites?arrivee=2026-12-20&depart=2026-12-23&type=Suite"
curl http://localhost:8001/hotel/reservations

curl -X POST http://localhost:8001/hotel/reservations \
  -H "Content-Type: application/json" \
  -d '{"client": "Alice Durand", "chambre_numero": 202,
       "arrivee": "2026-12-10", "depart": "2026-12-13",
       "nb_personnes": 2, "services": ["petit-dejeuner"]}'

curl -X POST http://localhost:8001/hotel/reservations/RES-2026-0005/annuler
curl http://localhost:8001/hotel/reservations/RES-2026-0005/mail-confirmation
```

## Agent

Graphe LangGraph, sans `create_agent` : `START → llm → tools → llm → END`
(boucle, max 5 appels d'outils, voir `agent.py`). Le LLM est appelé via
LiteLLM (`litellm.completion`, voir `llm.py`), modèle `LLM_MODEL`
(défaut `groq/qwen/qwen3.8-27b`), clé `GROQ_API_KEY`, temperature 0.

**Appel d'outils natif** : le LLM reçoit les schémas OpenAI-style des
outils et renvoie des `tool_calls` (vérifié en test réel avec
`groq/qwen/qwen3.8-27b` : l'outil et ses arguments sont corrects, pas
besoin de protocole JSON). Le nœud `tools` exécute l'outil demandé puis
le LLM formule la réponse finale en français à partir du résultat.

**Données Django** : avec un JWT utilisateur (`run_agent(..., jwt=...)`),
l'agent lit et écrit les VRAIES données Django via `django_client.py`
(base URL : env `DJANGO_API_URL`, défaut `http://localhost:8000`) —
chambres, prix, disponibilités, clients et réservations. Le prompt
système ne liste plus aucune chambre ni aucun prix en dur : l'agent
DOIT vérifier via les outils avant de répondre sur une disponibilité,
un prix ou une réservation, et ne jamais inventer de numéro de
réservation. Sans JWT, l'agent utilise les données en mémoire de
`tools.py` (comportement historique, endpoints `/hotel/*` inchangés).
Une erreur Django est remontée au LLM telle quelle : 400 chevauchement,
403 compte Reader en lecture seule (l'agent l'explique, sans inventer
de réservation), 401 sans token.

**Streaming** : `run_agent_stream(message, history=None, jwt=None)`
génère les mêmes appels d'outils (non-streamés), puis la réponse
finale en streaming (`litellm`, `stream=True`). Il yield des dicts
`{"type": "tool", "name": ..., "result": ...}` à chaque appel d'outil,
puis `{"type": "token", "text": ...}` par morceau de réponse, puis
`{"type": "done", "response": ...}`.

> ⚠️ Limite actuelle : l'endpoint HTTP `POST /agent/chat` (`main.py`,
> non modifié dans ce chantier) n'accepte pas de JWT — son schéma
> `ChatRequest` ne contient que `message`/`history`, et un champ `jwt`
> dans le corps est silencieusement ignoré par Pydantic. L'agent y
> répond donc avec les données en mémoire (ex. 101 à 69 €, chambre 203
> incluse), PAS avec les données Django. Pour brancher le JWT au HTTP,
> il faut ajouter `jwt: str | None = None` à `ChatRequest` et le passer
> à `run_agent` dans `_ask_agent` (chantier suivant / coordinateur).

Sans clé, les endpoints agent renvoient HTTP 503 avec le message
« clé GROQ_API_KEY manquante, ajoutez-la dans .env » — le service,
le compteur et les endpoints `/hotel/*` continuent de fonctionner.

L'agent est un **réceptionniste d'hôtel** : son prompt système
(`agent.py`) décrit les règles de réservation et impose la vérification
par les outils (voir « Outils hôtel » ci-dessous).

## Outils hôtel

Fonctions de `tools.py`, testables sans clé LLM (données en mémoire) :

| Fonction | Description |
| --- | --- |
| `verifier_disponibilite(arrivee, depart, type_chambre=None)` | Chambres libres sur `[arrivee, depart[` (départ exclu), filtre optionnel par type |
| `creer_reservation(client, chambre_numero, arrivee, depart, nb_personnes, services=[])` | Crée une réservation confirmée ; refuse dates invalides, capacité dépassée et chevauchement |
| `annuler_reservation(reservation_id)` | Statut → `annulee`, la chambre est libérée |
| `preparer_mail_confirmation(reservation)` | Objet + corps du mail de confirmation en français (sans envoi réel) |
| `lister_reservations(statut=None)` | Toutes les réservations, filtrées par statut si précisé |

**Outils de l'agent** (`agent_*` dans `tools.py`, appelés par `agent.py`) :
même interface, mais avec un paramètre `jwt` en premier. Avec un JWT,
ils passent par `django_client.py` (vraies données Django) ; sans JWT,
ils utilisent les fonctions en mémoire ci-dessus. L'agent expose aussi
`lister_chambres` et `lister_clients` (clients Django ou, sans JWT,
clients distincts des réservations en mémoire).

| Fonction agent | Description |
| --- | --- |
| `agent_verifier_disponibilites(jwt, arrivee, depart, type_chambre=None)` | Chambres libres Django (`GET /api/chambres/disponibles/`) ou mémoire |
| `agent_lister_chambres(jwt)` | Toutes les chambres Django ou mémoire |
| `agent_lister_reservations(jwt, statut=None)` | Réservations Django ou mémoire |
| `agent_lister_clients(jwt)` | Clients Django ou mémoire |
| `agent_creer_reservation(jwt, client, chambre_numero, arrivee, depart, nb_personnes, services=None)` | Crée en Django (`POST /api/reservations/`, client/chambre résolus par nom/numéro, total calculé par Django) ou en mémoire |
| `agent_annuler_reservation(jwt, reservation_id)` | Annule en Django (`PATCH /api/reservations/{id}/`, id numérique) ou en mémoire |
| `agent_preparer_mail_confirmation(jwt, reservation_id)` | Mail de confirmation depuis la réservation Django ou mémoire |

`django_client.py` lève `DjangoAPIError(status, detail)` avec le détail
Django (400 chevauchement, 403 Reader, 401 sans token, 404 introuvable).

Règles : une chambre est libre si aucune réservation **confirmée**
ne chevauche les dates (une réservation annulée ne bloque pas).
Total = nuits × prix/nuit + services (chaque service est facturé
une fois par séjour).

**Source de vérité des prix : Django** — 101 Standard 65 € (2 pers.),
102 Standard 75 € (2 pers.), 201 Deluxe 120 € (2 pers.),
202 Deluxe 135 € (3 pers.), 301 Suite 220 € (2 pers.),
302 Suite 250 € (4 pers., statut `occupee`), 401 Familiale 180 €
(4 pers.), 402 Familiale 150 € (5 pers., statut `maintenance`).
Les prix en mémoire ci-dessous (69 €, 119 €, …) ne sont que le jeu de
données historique des endpoints `/hotel/*` sans auth : l'agent ne
doit plus s'en servir comme vérité quand un JWT est fourni.

**Chambres (mémoire)** : 101 Standard 69 € (2 pers.), 102 Standard 69 € (2 pers.),
201 Deluxe 119 € (2 pers.), 202 Deluxe 119 € (2 pers.),
203 Deluxe 129 € (3 pers.), 301 Suite 219 € (3 pers.),
302 Suite 249 € (4 pers.), 401 Familiale 159 € (4 pers.).

**Services** : petit-dejeuner 12 €, parking 8 €, spa 25 €, menage 15 €.

**Réservations d'exemple (2026)** : RES-2026-0001 chambre 101 du
2026-12-20 au 2026-12-23 (Marie Dupont), RES-2026-0002 chambre 201 du
2026-11-30 au 2026-12-02 (Jean Martin), RES-2026-0003 chambre 301 du
2026-12-24 au 2026-12-27 (Sophie Bernard), RES-2026-0004 chambre 102
annulée (Paul Leroy). `reset_data()` restaure cet état initial.

## CopilotKit

`/copilotkit` et `/api/copilotkit` sont un **relais REST simple** :
ils acceptent un message (`{"message": "..."}` ou un tableau
`messages`) et renvoient `{"response": "..."}`.

## Streaming SSE

`POST /agent/chat/stream` (et l'alias `POST /copilotkit/stream`)
renvoient un flux `text/event-stream` d'événements `data: {...}` :

| Événement | Contenu |
|-----------|---------|
| `{"type": "token", "text": "..."}` | morceau de réponse, au fur et à mesure |
| `{"type": "tool", "name": "...", "result": "..."}` | appel d'outil (si l'agent en fait) |
| `{"type": "done", "response": "..."}` | fin du flux, réponse complète |
| `{"type": "error", "error": "..."}` | erreur (ex. clé Groq manquante), puis fin propre |

Corps accepté : `{"message": "...", "history": [...], "jwt": "..."}`.
Le `jwt` (optionnel, transmis par Django) sert aux outils qui appellent
Django. Sans clé Groq, le flux renvoie un événement `error`, pas un
plantage HTTP. `/agent/chat` non-streaming reste inchangé.

Voie normale : `agent.run_agent_stream(message, history, jwt)`.
**Fallback temporaire** (tant que `run_agent_stream` n'existe pas dans
`agent.py`) : le streaming passe directement par LiteLLM sur la réponse
finale (`_fallback_stream` dans `main.py`) — même prompt système, mais
sans graphe LangGraph ni outils. À remplacer par `run_agent_stream` dès
qu'il est livré.

## AG-UI / CopilotKit runtime

`POST /copilotkit/ag-ui` est un **serveur AG-UI minimal** : il accepte un
`RunAgentInput` (`{threadId, runId, messages: [{role, content}], ...}`)
et renvoie des événements AG-UI (`RUN_STARTED`, `TEXT_MESSAGE_START`,
`TEXT_MESSAGE_CONTENT`, `TEXT_MESSAGE_END`, `RUN_FINISHED`, `RUN_ERROR`).
Vérifié avec le vrai client `HttpAgent` de `@ag-ui/client`.

Côté frontend (`src/app/api/copilotkit/route.ts`), le runtime
**CopilotKit v2** est branché en mode `single-route` :
`CopilotRuntime` + `createCopilotRuntimeHandler` (`@copilotkit/runtime/v2`)
avec un `HttpAgent` pointant sur `/copilotkit/ag-ui`. Une enveloppe
CopilotKit (`{method: "agent/run", params: {agentId: "default"}, body:
<RunAgentInput>}`) est déléguée au runtime ; tout autre corps
(`{message, stream}`) passe par le relais SSE/JSON classique.

Notes de version (constatées, pas supposées) :
- `@copilotkit/runtime` installé est en **1.90.2** (le TP visait ^1.10.4).
  Le helper v1 `copilotRuntimeNextJSAppRouterEndpoint` existe dans le
  bundle v1 mais exige un `serviceAdapter` (GroqAdapter, …), pas un
  `HttpAgent` ; l'équivalent v2 n'est pas livré (les `.d.mts` de `v2`
  référencent `./lib/integrations/nextjs/app-router.mjs`, absent du
  paquet). D'où le montage via `createCopilotRuntimeHandler`
  (mode `single-route`) au lieu du helper Next.js.
- `HttpAgent` vient de `@ag-ui/client`, dépendance **transitive** de
  `@copilotkit/runtime` (pas déclarée dans `package.json`) : elle est
  installée via le lockfile, mais un `npm install` sans lockfile
  pourrait ne pas la fournir — à déclarer explicitement si la voie
  AG-UI devient le chemin principal.
- Le frontend React CopilotKit (`<CopilotKit runtimeUrl>` /
  `useCopilotChat`, option `useSingleEndpoint`) n'est pas encore branché
  sur cette route : c'est le chantier frontend. La route, elle, répond
  déjà aux enveloppes `agent/run`.
