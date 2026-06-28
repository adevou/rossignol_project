# Docker & déploiement

## Services Docker Compose

| Service | Image | Port local | Rôle |
|---------|-------|------------|------|
| `db` | postgres:15 | - (interne) | Base de données |
| `web` | liksoft/likos:v16-0-4 | 4300→8069 | Odoo API + back-office |
| `frontend` | build `Dockerfile.dev` | 3000 | Next.js |
| `redis` | redis:7-alpine | 6379 | Cache (prévu) |
| `docs` | build `docs/app/Dockerfile.dev` | 5173 | Portail documentation |
| `nginx` | nginx:1.25-alpine | 80, 443 | Profil `production` |

## Démarrage local

```bash
# Stack complète (dev)
docker compose up -d

# Services individuels
docker compose up db web -d
docker compose up frontend -d --build
docker compose up docs -d --build

# Logs
docker compose logs -f frontend

# Arrêt
docker compose down
```

## URLs locales

| Service | URL |
|---------|-----|
| Site client | http://localhost:3000 |
| API (via proxy) | http://localhost:3000/api/v1/health |
| Odoo direct | http://localhost:4300 |
| Documentation | http://localhost:5173 |
| Redis | localhost:6379 |

## Variables d'environnement

Template : `config/env.production.template`

| Variable | Description |
|----------|-------------|
| `RUNNING_ENV` | `development` / `production` |
| `CORS_ALLOWED_ORIGINS` | Origins autorisées (CSV) |
| `JWT_SECRET_KEY` | Clé JWT (à générer) |
| `REDIS_PASSWORD` | Mot de passe Redis |
| `POSTGRES_*` | Credentials PostgreSQL |
| `SEED_MESSAGES_*` | SMS + Email via [messages.seed.tg](https://messages.seed.tg) |

## Production

### Nginx

Config : `config/nginx/rossignol.conf`

| Domaine | Backend |
|---------|---------|
| `api.rossignol-karaoke.com` | Odoo :8069 |
| `rossignol-karaoke.com` | Next.js :3000 |

```bash
docker compose --profile production up -d
```

### Checklist déploiement

- [ ] Copier `config/env.production.template` → `.env.production`
- [ ] Générer secrets (`openssl rand -hex 32`)
- [ ] Configurer certificats SSL Let's Encrypt
- [ ] Corriger upstream Nginx pour réseau Docker (`web:8069`, `frontend:3000`)
- [ ] Installer module Odoo sur la base production
- [ ] Charger photos HD des salles
- [ ] Configurer sauvegarde PostgreSQL quotidienne
- [ ] Tester healthcheck : `/api/v1/health`

## Volumes persistants

| Volume | Contenu |
|--------|---------|
| `dev-app-db` | Données PostgreSQL |
| `frontend_node_modules` | Dépendances npm frontend |
| `redis-data` | Données Redis |
| `nginx-cache` / `nginx-logs` | Cache & logs Nginx |