# Guide développeur

## Prérequis

| Outil | Version |
|-------|---------|
| Docker & Docker Compose | Récent |
| Node.js | 20+ (dev local frontend/docs) |
| Git | Avec support sous-modules |

## Cloner le projet

```bash
git clone git@github.com:adevou/rossignol-booking.git
cd rossignol-booking

# Initialiser les sous-modules
git submodule update --init --recursive
```

### Sous-modules

| Chemin | Dépôt |
|--------|-------|
| `addons/rossignol_booking` | Module Odoo |
| `frontend` | Application Next.js |
| `docs/components` | Package docs-apps |

## Démarrage rapide

```bash
# 1. Lancer toute la stack
docker compose up -d

# 2. Installer le module Odoo (première fois)
# → http://localhost:4300 → Apps → Rossignol Booking → Installer

# 3. Tester
curl http://localhost:4300/api/v1/health
curl http://localhost:3000/api/v1/salles
open http://localhost:3000
open http://localhost:5173   # Documentation
```

## Développement frontend (hors Docker)

```bash
cd frontend
npm install
ODOO_API_URL=http://localhost:4300 npm run dev
```

## Développement documentation

```bash
cd docs/app
npm install
npm run dev
# → http://localhost:5173
```

Identifiants docs (config par défaut) :
- Admin : `admin@sedana.tg` / `rossignol2026`
- Dev : `dev@sedana.tg` / `dev2026`

## Développement module Odoo

Le module est monté en volume : `./addons:/mnt/extra-addons`

Après modification Python/XML :

```bash
# Redémarrer Odoo
docker compose restart web

# Ou mettre à jour le module depuis Odoo
# Apps → Rossignol Booking → Upgrade
```

## Commandes utiles

```bash
# État des services
docker compose ps

# Logs Odoo
docker compose logs -f web

# Rebuild frontend
docker compose up frontend -d --build

# Accès shell Odoo
docker compose exec web bash

# Accès PostgreSQL
docker compose exec db psql -U sedana -d postgres
```

## Conventions de code

| Zone | Convention |
|------|------------|
| Modèles Odoo | Préfixe `rossignol.` |
| API | Préfixe `/api/v1/`, réponses `{ success, data/error }` |
| Frontend | TypeScript strict, composants shadcn/ui |
| Commits | Messages en français, phrases complètes |

## Tests

> Aucun test automatisé n'est encore en place. Recommandé :

- Tests API : `pytest` ou scripts curl
- Tests frontend : Playwright ou Cypress
- Tests E2E : parcours réservation complet