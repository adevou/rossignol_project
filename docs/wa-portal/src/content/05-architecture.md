# Architecture globale

## Vue d'ensemble (production juin 2026)

```mermaid
flowchart TB
    subgraph Meta["Meta / 360dialog"]
        WABA[WABA SEDANA +228 70 42 21 48]
        API360[waba-v2.360dialog.io]
    end

    subgraph Edge["Edge sedana.cc"]
        CF[Cloudflare Tunnel]
        GW[dialog360-gateway :4310]
    end

    subgraph Hub["Stack wa-hub-sedana - Odoo"]
        WH[cloud_webhook]
        RT[Router + consent + langue]
        TN[Tenants + liens]
        OUT[Cloud API Client]
        PAGES[/wa/consent services otp payment/]
    end

    subgraph Clients["Backends clients"]
        RK[api-rossignol.sedana.cc]
        ZN[ZENA :9610]
        MT[METEO local hub]
    end

    WABA --> API360
    API360 -->|webhook POST| CF
    CF --> GW
    GW --> WH
    WH --> RT
    RT --> TN
    RT -->|forward signé| RK
    RT -->|forward| ZN
    RT --> MT
    RT --> OUT
    OUT --> API360
    API360 --> WABA
    PAGES -.-> RT
```

## Modes de déploiement

### Mode A - Pilote monolithique (historique)

Hub et bot Rossignol sur **le même Odoo** (`sedana_baileys`). **Remplacé** en production.

### Mode B - Fédéré (actuel)

- Hub : stack **wa-hub-sedana** (`wa-api.sedana.cc`)
- Clients : stacks dédiées (Rossignol `:4300`, ZENA `:9610`…)
- Webhook Meta → **gateway** → hub → forward HTTP → réponses Cloud API

```
Webhook → gateway:4310 → cloud_webhook → router → POST client/incoming → send_messages
```

## Responsabilités par composant

| Composant | Responsabilité |
|-----------|----------------|
| **360dialog** | BSP, clé API, webhook Meta, facturation |
| **Cloudflare Tunnel** | HTTPS public |
| **dialog360-gateway** | Vérif webhook GET/POST, proxy vers Odoo, fan-out |
| **Hub webhook** | Parse payload, mark_read, routage |
| **Consentement** | CGU avant tout traitement |
| **Session hub** | `phone`, `lang`, `tenant_code`, TTL 30 min |
| **Tenant registry** | Codes, `backend_url`, clés API |
| **Router** | Consent → langue → PLUS → forward |
| **Fenêtre 24h** | Garde-fou envois proactifs |
| **Cloud client** | `POST /messages`, interactifs, images |
| **Backend client** | Bot métier (réservation, ZENA…) |

## Flux message entrant (fédéré)

```mermaid
sequenceDiagram
    participant M as Meta
    participant G as Gateway
    participant H as Hub
    participant C as Client backend

    M->>G: POST webhook
    G->>H: forward payload
    H->>H: consent OK, langue, record_inbound
    alt Pas de tenant
        H-->>M: menu PLUS / liste clients
    else Tenant connu
        H->>C: POST /api/v1/whatsapp/incoming
        C-->>H: { messages: [...] }
        H->>M: POST /messages (skip_window sur réponse)
    end
```

## Séparation modules Odoo

| Module | Instance | Contenu |
|--------|----------|---------|
| `sedana_whatsapp_hub` | Hub SEDANA | Webhook, tenants, router, consent, fenêtre 24h, portal |
| `plus_weather_wa` | Hub | Tenant METEO |
| `sedana_whatsapp_hub_flow` | Hub | Flows WhatsApp |
| `sedana_baileys` + bot | Rossignol | Endpoint incoming, parcours réservation |
| `rossignol_booking` | Rossignol | Salles, réservations - **sans** clé 360dialog |

## Domaines sedana.cc

| Hostname | Service |
|----------|---------|
| `wa-api.sedana.cc` | Gateway hub + API (`/api/`, `/wa/`, `/paygate/`) |
| `wa-portal.sedana.cc` | Pages PLUS + doc portal (tunnel → hub :4310) |
| `api-rossignol.sedana.cc` | Backend Rossignol |
| `rossignol.sedana.cc` | Frontend Rossignol |
| `ws-rossignol.sedana.cc` | WebSocket créneaux |