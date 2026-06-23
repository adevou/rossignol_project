# Stack technologique

## Hub SEDANA

| Couche | Technologie | Version |
|--------|-------------|---------|
| Runtime | Python / Odoo | 16 (LikOS) |
| HTTP | Werkzeug controllers | — |
| HTTP client | `urllib` / `requests` (forward) | — |
| Base de données | PostgreSQL | 15 |
| Cache | Redis | 7 (sessions JWT autres services) |

## WhatsApp Cloud API

| Environnement | Base URL | Endpoint messages |
|---------------|----------|-------------------|
| **Production** | `https://waba-v2.360dialog.io` | `POST /messages` |
| **Sandbox** | `https://waba-sandbox.360dialog.io` | `POST /v1/messages` |
| Webhook config | `{base}/v1/configs/webhook` | POST |

Headers :

```
Content-Type: application/json
D360-API-KEY: {clé tenant hub}
```

## Edge & réseau

| Composant | Rôle |
|-----------|------|
| **cloudflared** | Tunnel nommé (`CLOUDFLARE_TUNNEL_TOKEN`) |
| **Docker Compose** | Orchestration locale |
| **Alpine + cloudflared** | Image custom entrypoint (`services/cloudflared`) |

## Documentation (ce portail)

| Composant | Technologie |
|-----------|-------------|
| UI | React 19 + Vite 7 |
| Package | `docs-apps` (sous-module `docs/components`) |
| Port dev | **5174** |
| Markdown | `src/content/*.md` |

## Backends clients (exemple Rossignol)

| Couche | Technologie |
|--------|-------------|
| API | Odoo 16 + `rossignol_booking` |
| Frontend | Next.js 14 |
| WS créneaux | Node.js + Redis pub/sub |
| SMS/Email OTP | SEED Messages API |

## Variables d'environnement hub (référence)

```bash
# Cloudflare
CLOUDFLARE_TUNNEL_TOKEN=...
PUBLIC_API_URL=https://wa-api.sedana.cc

# 360dialog production
WHATSAPP_CLOUD_ENABLED=true
WHATSAPP_CLOUD_API_KEY=...
WHATSAPP_CLOUD_API_BASE=https://waba-v2.360dialog.io
WHATSAPP_CLOUD_VERIFY_TOKEN=rossignol-cloud

# Hub mode
WHATSAPP_HUB_MODE=federated   # local | federated
```