# Docker et déploiement

## Services monorepo (pilote)

| Service | Port | Rôle |
|---------|------|------|
| `web` | 4300→8069 | Odoo hub + bot pilote |
| `cloudflared` | — | Tunnel HTTPS |
| `wa-portal-docs` | 5174 | Cette documentation |
| `db` | 5432 | PostgreSQL |
| `redis` | 6379 | Cache |

## Lancer la documentation WA Portal

```bash
docker compose up -d wa-portal-docs
# http://localhost:5174
```

Ou en local :

```bash
cd docs/wa-portal && npm install && npm run dev
```

## Lancer le hub (tunnel + WhatsApp)

```bash
cp config/env.development.template .env
# Renseigner CLOUDFLARE_TUNNEL_TOKEN, WHATSAPP_CLOUD_API_KEY

./scripts/setup-cloudflare-tunnel.sh
```

## Cloudflare Tunnel — hostnames

| Hostname | Service Docker |
|----------|----------------|
| `api-rossignol.sedana.cc` | `http://web:8069` |
| `rossignol.sedana.cc` | `http://frontend:3000` |
| `ws-rossignol.sedana.cc` | `http://creneaux-ws:3001` |
| `wa-portal.sedana.cc` | `http://wa-portal-docs:5174` (cible) |

## Variables `.env` hub

```bash
CLOUDFLARE_TUNNEL_TOKEN=...
PUBLIC_API_URL=https://api-rossignol.sedana.cc
WHATSAPP_CLOUD_ENABLED=true
WHATSAPP_CLOUD_API_KEY=...
WHATSAPP_CLOUD_API_BASE=https://waba-v2.360dialog.io
ODOO_PUBLIC_URL=https://api-rossignol.sedana.cc
```

## Déploiement cible (SEDANA dédié)

```mermaid
flowchart LR
    subgraph VPS_SEDANA["VPS SEDANA"]
        HUB[Odoo sedana_whatsapp_hub]
        CF[cloudflared]
    end
    subgraph VPS_ROSSIGNOL["VPS / stack Rossignol"]
        RK[Odoo rossignol_booking]
    end
    CF --> HUB
    HUB -->|HTTPS| RK
```

| Instance | Modules |
|----------|---------|
| Hub SEDANA | `sedana_whatsapp_hub` |
| Rossignol | `sedana_whatsapp_client`, `rossignol_booking` |

## Santé

```bash
curl https://api-rossignol.sedana.cc/api/v1/health
curl https://api-rossignol.sedana.cc/api/v1/whatsapp/cloud/webhook?hub.mode=subscribe&hub.verify_token=rossignol-cloud&hub.challenge=test
```

## Mise à jour module

```bash
docker exec rossignol-booking-web-1 odoo -u sedana_baileys -d db-dev --stop-after-init --http-port=8070
docker compose restart web
```