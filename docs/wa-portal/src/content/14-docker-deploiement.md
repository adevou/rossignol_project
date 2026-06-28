# Docker et déploiement

## Deux stacks indépendantes (production)

```mermaid
flowchart TB
    subgraph VPS["VPS SEDANA (172.81.177.125)"]
        subgraph HubStack["wa-hub-sedana"]
            GW[dialog360-gateway :4310]
            HWEB[Odoo hub :8069]
            HDB[(PostgreSQL)]
            HCF[cloudflared]
        end
        subgraph RossStack["rossignol-booking"]
            RWEB[Odoo :4300]
            RFE[frontend :3000]
            RDB[(PostgreSQL)]
            RCF[cloudflared]
        end
    end
    CF[Cloudflare] --> HCF
    CF --> RCF
    HCF --> GW --> HWEB
    RCF --> RWEB
    RCF --> RFE
```

## Stack hub (`wa-hub-sedana`)

| Service | Port hôte | Rôle |
|---------|-----------|------|
| `dialog360-gateway` | **4310** | Webhook 360dialog → proxy Odoo |
| `web` | 8069 (interne) | Odoo `sedana_whatsapp_hub` |
| `db` | - | PostgreSQL 15 |
| `cloudflared` | - | Tunnel HTTPS (profile `tunnel`) |

```bash
cd wa-hub-sedana
cp config/env.development.template .env
# Renseigner CLOUDFLARE_TUNNEL_TOKEN, WHATSAPP_CLOUD_API_KEY, WA_HUB_ADMIN_API_KEY

docker compose up -d web db
docker compose --profile tunnel up -d cloudflared
```

Variables clés :

```bash
PUBLIC_WA_API_URL=https://wa-api.sedana.cc
PUBLIC_WA_PORTAL_URL=https://wa-portal.sedana.cc
WHATSAPP_CLOUD_VERIFY_TOKEN=rossignol-cloud
WA_HUB_ADMIN_API_KEY=...
```

## Stack Rossignol (`rossignol-booking`)

| Service | Port hôte | Rôle |
|---------|-----------|------|
| `web` | 4300→8069 | Odoo + `sedana_baileys` + `rossignol_booking` |
| `frontend` | 3000 | Next.js |
| `creneaux-ws` | 3001 | WebSocket créneaux |
| `db` | 5432 | PostgreSQL |
| `redis` | 6379 | Cache / pub-sub |
| `cloudflared` | - | Tunnel HTTPS |
| `wa-portal-docs` | 5174 | Cette documentation |

```bash
cd rossignol-booking
cp config/env.development.template .env

docker compose up -d web frontend db redis
```

Variables clés Rossignol :

```bash
WHATSAPP_PROVIDER=wa_hub
WA_HUB_API_URL=https://wa-api.sedana.cc
WA_HUB_TENANT_CODE=ROSSIGNOL
ROSSIGNOL_BACKEND_API_KEY=...
BAILEYS_ENABLED=false
ODOO_PUBLIC_URL=https://api-rossignol.sedana.cc
```

## Lancer la documentation WA Portal (local)

```bash
docker compose up -d wa-portal-docs
# http://localhost:5174
```

Ou en local :

```bash
cd docs/wa-portal && npm install && npm run dev
```

## Cloudflare Tunnel - hostnames

| Hostname | Stack | Service |
|----------|-------|---------|
| `wa-api.sedana.cc` | Hub | Gateway `:4310` → Odoo |
| `wa-portal.sedana.cc` | Hub | Odoo pages `/wa/*` |
| `api-rossignol.sedana.cc` | Rossignol | `http://web:8069` |
| `rossignol.sedana.cc` | Rossignol | `http://frontend:3000` |
| `ws-rossignol.sedana.cc` | Rossignol | `http://creneaux-ws:3001` |

## Modules par instance

| Instance | Modules |
|----------|---------|
| Hub SEDANA | `sedana_whatsapp_hub`, `sedana_whatsapp_hub_flow`, `plus_weather_wa`, `sedana_paygate`, `sedana_link_owl` |
| Rossignol | `sedana_baileys`, `rossignol_booking`, `sedana_paygate` |

## Santé

```bash
# Hub (via gateway)
curl -s https://wa-api.sedana.cc/api/v1/whatsapp/health
curl -s https://wa-api.sedana.cc/gateway/status

# Rossignol
curl -s https://api-rossignol.sedana.cc/api/v1/health

# Webhook verify
curl -s "https://wa-api.sedana.cc/api/v1/whatsapp/cloud/webhook?hub.mode=subscribe&hub.verify_token=rossignol-cloud&hub.challenge=test"
```

## Mise à jour module

### Hub

```bash
docker exec wa-hub-sedana-web-1 odoo -u sedana_whatsapp_hub -d db-dev --stop-after-init --http-port=8070
docker compose restart web
```

### Rossignol

```bash
docker exec rossignol-booking-web-1 odoo -u sedana_baileys -d db-dev --stop-after-init --http-port=8070
docker compose restart web
```

## Synchronisation clés API

```bash
./scripts/sync-rossignol-hub-key.sh
```

Copie les clés actives du tenant ROSSIGNOL depuis le hub vers le `.env` Rossignol.

## Déploiement distant

Script disponible : `scripts/deploy-remote.sh` - **ne pas exécuter sans demande explicite**.