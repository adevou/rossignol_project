# Frontend Next.js

## Structure du projet

```
frontend/
├── src/
│   ├── app/                    # App Router (pages)
│   │   ├── page.tsx            # Accueil
│   │   ├── reservation/        # Formulaire réservation
│   │   ├── confirmation/       # Confirmation
│   │   ├── contact/            # Contact
│   │   ├── layout.tsx          # Layout global + metadata SEO
│   │   └── globals.css         # Styles Tailwind + variables CSS
│   ├── components/
│   │   ├── ui/                 # shadcn/ui (Button, Card, Calendar…)
│   │   ├── header.tsx
│   │   ├── footer.tsx
│   │   ├── salle-card.tsx
│   │   ├── salle-selector.tsx
│   │   ├── time-selector.tsx
│   │   ├── person-selector.tsx
│   │   └── circonstance-selector.tsx
│   ├── lib/
│   │   ├── api.ts              # Client API
│   │   └── utils.ts            # Helpers (formatPrice, parsePhone…)
│   ├── hooks/
│   │   └── use-toast.ts
│   └── types/
│       └── index.ts            # Types TypeScript
├── public/                     # Assets statiques
├── Dockerfile                  # Build production (standalone)
├── Dockerfile.dev              # Dev avec hot reload
└── next.config.js              # Rewrites API + images
```

## Client API (`src/lib/api.ts`)

Toutes les requêtes passent par `NEXT_PUBLIC_API_URL` (défaut `/api/v1`).

| Fonction | Endpoint |
|----------|----------|
| `getSalles()` | `GET /salles` |
| `getSalle(id)` | `GET /salles/{id}` |
| `getSalleCreneaux(...)` | `GET /salles/{id}/creneaux` |
| `checkDisponibilite(...)` | `POST /salles/{id}/check-disponibilite` |
| `getCirconstances()` | `GET /circonstances` |
| `createReservation(...)` | `POST /reservations` |
| `getReservationByReference(...)` | `GET /reservations/{ref}` |
| `cancelReservation(...)` | `POST /reservations/{ref}/cancel` |

## Formulaire de réservation

Validation Zod (`formSchema`) :

- Prénoms min. 2 caractères
- Email valide
- Téléphone min. 8 caractères
- Salle, personnes, date, heure, durée obligatoires

### Durées proposées

1h, 2h, 3h, 4h, 5h — défaut **1h** (spec = 2h minimum).

### Heures proposées

15:00 – 22:00 (codées en dur, non dynamiques depuis l'API créneaux).

## Docker

### Développement (`Dockerfile.dev`)

```bash
docker compose up frontend -d --build
# → http://localhost:3000
```

- Hot reload activé
- Volume `./frontend:/app`
- `ODOO_API_URL=http://web:8069`

### Production (`Dockerfile`)

Build multi-stage → output `standalone` → `node server.js`

## Variables d'environnement

| Variable | Défaut | Description |
|----------|--------|-------------|
| `NEXT_PUBLIC_API_URL` | `/api/v1` | Base URL API côté client |
| `ODOO_API_URL` | `http://localhost:4300` | URL Odoo pour rewrites serveur |