# Stack technologique

## Architecture - deux stacks indépendantes

| Stack | Dépôt | Port hôte | Domaine |
|-------|-------|-----------|---------|
| **Hub SEDANA** | `wa-hub-sedana` | `:4310` (via gateway) | `wa-api.sedana.cc`, `wa-portal.sedana.cc` |
| **Rossignol** | `rossignol-booking` | `:4300` | `api-rossignol.sedana.cc`, `rossignol.sedana.cc` |

## Hub SEDANA

| Couche | Technologie | Version |
|--------|-------------|---------|
| Runtime | Python / Odoo (LikOS) | 16 |
| HTTP | Werkzeug controllers | - |
| HTTP client | `urllib` / `requests` (forward) | - |
| Base de données | PostgreSQL | 15 |
| Edge | Cloudflare Tunnel + **dialog360-gateway** (Node.js) | - |

### Gateway `dialog360-gateway`

Composant Node.js en production (non versionné dans `rossignol-booking`) :

| Rôle | Détail |
|------|--------|
| Vérification webhook | GET `hub.verify_token` |
| Proxy | Fan-out POST vers Odoo hub (`http://web:8069`) |
| Port public | `:4310` sur le VPS hub |
| Statut | `GET /gateway/status` |

## WhatsApp Cloud API

| Environnement | Base URL | Endpoint messages |
|---------------|----------|-------------------|
| **Production** | `https://waba-v2.360dialog.io` | `POST /messages` |
| **Sandbox** | `https://waba-sandbox.360dialog.io` | `POST /v1/messages` |
| Webhook config | `{base}/v1/configs/webhook` | POST |

Headers :

```
Content-Type: application/json
D360-API-KEY: {clé hub SEDANA}
```

## Edge & réseau

| Composant | Rôle |
|-----------|------|
| **cloudflared** | Tunnel nommé (`CLOUDFLARE_TUNNEL_TOKEN`) |
| **dialog360-gateway** | Terminaison webhook, proxy Odoo |
| **Docker Compose** | Orchestration par stack |
| **Alpine + cloudflared** | Image custom (`services/cloudflared`) |

## Documentation (ce portail)

| Composant | Technologie |
|-----------|-------------|
| UI | React 19 + Vite 7 |
| Package | `docs-apps` (sous-module `docs/components`) |
| Port dev | **5174** |
| Markdown | `src/content/*.md` |

## Backend Rossignol

| Couche | Technologie |
|--------|-------------|
| API | Odoo 16 + `rossignol_booking` + `sedana_baileys` |
| Frontend | Next.js 14 |
| WS créneaux | Node.js + Redis pub/sub |
| SMS/Email OTP | SEED Messages API |
| Provider WA | `WHATSAPP_PROVIDER=wa_hub` (forward via hub) |

## Variables d'environnement hub (référence)

```bash
# Cloudflare
CLOUDFLARE_TUNNEL_TOKEN=...
PUBLIC_WA_API_URL=https://wa-api.sedana.cc
PUBLIC_WA_PORTAL_URL=https://wa-portal.sedana.cc

# 360dialog production
WHATSAPP_CLOUD_ENABLED=true
WHATSAPP_CLOUD_API_KEY=...
WHATSAPP_CLOUD_API_BASE=https://waba-v2.360dialog.io
WHATSAPP_CLOUD_VERIFY_TOKEN=rossignol-cloud

# Admin API
WA_HUB_ADMIN_API_KEY=...

# PayGate (paiements PLUS hub)
PAYGATE_AUTH_TOKEN=...
PAYGATE_ENABLED=true
```

## Variables Rossignol (référence)

```bash
WHATSAPP_PROVIDER=wa_hub
WA_HUB_API_URL=https://wa-api.sedana.cc
WA_HUB_TENANT_CODE=ROSSIGNOL
ROSSIGNOL_BACKEND_API_KEY=...
BAILEYS_ENABLED=false
```