# HôtelIA — Frontend (TP Agent IA)

Application métier type CRM/ERP : hôtel, chambres, réservations, clients, avec un agent IA.
Interface en français, thème sombre et élégant.

## Stack

- **Next.js 15.5** (App Router) + **TypeScript** + **React 19**
- **Tailwind CSS 3.4** (+ composants shadcn/ui recréés à la main dans `src/components/ui/` :
  Button, Card, Input, Badge — voir note ci-dessous)
- **Recharts** pour les graphiques
- **CopilotKit** (`@copilotkit/react-core`, `@copilotkit/react-ui`, `@copilotkit/runtime`)
  installé comme dépendance ; le panneau de chat (`src/components/ChatPanel.tsx`)
  appelle le BFF `/api/copilotkit`, qui relaie vers le backend agent.

## Installation & lancement

```bash
cd frontend
npm install
npm run dev      # http://localhost:3000
npm run build    # build de production
npm start        # http://localhost:3000 (après build)
```

## Configuration

Copier `.env.example` vers `.env.local` si besoin (aucun secret requis) :

```bash
cp .env.example .env.local
```

- `NEXT_PUBLIC_API_URL` : backend FastAPI du compteur (défaut `http://localhost:8001`)
- `AGENT_BACKEND_URL` : backend agent IA (défaut `http://localhost:8001/agent`)

## Pages

| Route | Contenu |
|---|---|
| `/` | Dashboard : 4 KPI calculés depuis Django (taux d'occupation, revenus totaux 2026, réservations en cours, chambres libres), revenus par mois 2026, camembert (statuts des réservations), barres (revenus par type de chambre), dernières réservations, dernières réservations créées, chat agent |
| `/login` | Connexion réelle via Django (JWT) + boutons démo Admin (`admin` / `admin123`) et Reader (`reader` / `reader123`) → `/` |
| `/chambres` | 8 chambres (Django) : recherche, filtres par type (Standard, Deluxe, Suite, Familiale) et statut (Libre, Occupée, En maintenance), prix/nuit, capacité |
| `/reservations` | Tableau des réservations (Django) : client, chambre, dates, nuits, services, total, statut, avec filtres par statut |
| `/clients` | Liste des clients (Django) : recherche, séjours, dépenses totales, dernière visite (calculés depuis les réservations) |
| `/compteur` | Compteur + / − temps réel via `/api/counter` → FastAPI, fallback local si FastAPI absent |
| `/agent` | Panneau de chat « Agent IA » via `/api/copilotkit` → backend agent |

## Données (100 % live, via Django)

Toutes les données viennent de Django via le BFF Next.js `/api/django/*`
(`src/app/api/django/[...path]/route.ts`, timeout 15 s, JWT Bearer relayé).
Authentification réelle : `POST /api/django/auth/login` → Django
`POST /api/auth/token/` (JWT). Le frontend ne contient plus aucune donnée
métier en dur : `src/lib/data.ts` ne contient que des types alignés Django,
des helpers de formatage et des fonctions d'agrégation pures.

Seed Django (`python manage.py seed_demo`) :

- **8 chambres** : 101 Standard (65 €/nuit), 102 Standard (75 €), 201 Deluxe (120 €),
  202 Deluxe (135 €), 301 Suite (220 €), 302 Suite (250 €, occupée),
  401 Familiale (180 €), 402 Familiale (150 €, en maintenance) — 6 libres, 1 occupée, 1 en maintenance
- **5 clients** : Sophie Martin, Karim Haddad, Emma Dubois, Lucas Bernard, Sara Benali
- **5 réservations 2026** : r1 chambre 101 10→13 mars confirmée 215 €,
  r2 chambre 201 5→8 avril confirmée 385 €, r3 chambre 301 1→4 mai terminée 672 €,
  r4 chambre 101 11→12 mars annulée, r5 chambre 401 15→20 juin confirmée 945 €
  (revenus totaux hors annulées : 2 217 € ; 3 confirmées, 1 terminée, 1 annulée ;
  taux d'occupation 1/8 = 13 % ; 0 réservation en cours au 26 nov. 2026)
- **Comptes démo** : `admin` / `admin123` (Admin, écriture) et `reader` / `reader123`
  (Reader, lecture seule — Django renvoie 403 sur toute écriture)

## API (BFF Next.js)

- `POST /api/django/auth/login` : relaie vers Django `/api/auth/token/` ; renvoie
  `{ access, refresh, username, role }` (le rôle est déduit du compte démo, Django
  faisant foi pour l'autorisation).
- `GET/POST/PATCH/DELETE /api/django/<path>` : relaie vers Django `/api/<path>`
  avec le header `Authorization: Bearer <token>` reçu du client.
- `GET/POST /api/counter` : relaie vers `http://localhost:8001/counter` ; fallback local en mémoire si FastAPI est arrêté — la page ne plante jamais.
- `POST /api/copilotkit` : relaie `{"message": "…"}` vers le backend agent (`http://localhost:8001/agent` ou Django plus tard) ; renvoie un message clair si le backend est indisponible.

## Notes

- **shadcn/ui** : la CLI `shadcn` n'a pas été utilisée ; les composants (Button, Card, Input, Badge)
  ont été créés à la main dans `src/components/ui/` dans le style shadcn (CVA + `cn()`).
- **CopilotKit** : packages installés ; le chat utilise un panneau élégant qui appelle `/api/copilotkit`
  tant que le runtime CopilotKit n'est pas branché à un backend agent compatible.
  Aucune clé API n'est inventée ni stockée dans le code.
- Données du dashboard et des pages : **données d'exemple** dans `src/lib/data.ts`.
- Aucune clé API ni mot de passe dans le code.
