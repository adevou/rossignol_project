# Architecture globale

## Vue d'ensemble

```mermaid
flowchart TB
    subgraph Meta["Meta / 360dialog"]
        WABA[WABA Sedana +228 70 42 21 48]
        API360[waba-v2.360dialog.io]
    end

    subgraph Edge["Edge sedana.cc"]
        CF[Cloudflare Tunnel]
    end

    subgraph Hub["SEDANA WA Hub — Odoo sedana_whatsapp_hub"]
        WH[Webhook Controller]
        RT[Router + Session Manager]
        TN[Tenant Registry]
        OUT[Cloud API Client]
    end

    subgraph Clients["Backends clients"]
        RK[api-rossignol.sedana.cc]
        SD[api-seed.sedana.cc]
        AY[api-ayael.sedana.cc]
    end

    WABA --> API360
    API360 -->|webhook POST| CF
    CF --> WH
    WH --> RT
    RT --> TN
    RT -->|forward| RK
    RT -->|forward| SD
    RT -->|forward| AY
    RT --> OUT
    OUT --> API360
    API360 --> WABA
```

## Modes de déploiement

### Mode A — Pilote monolithique (actuel)

Hub et bot Rossignol sur **le même Odoo** (`sedana_baileys`). Routage par `tenant_code` en local. Pas de forward HTTP.

```
Webhook → cloud_webhook.py → whatsapp_bot.py (ROSSIGNOL)
```

### Mode B — Fédéré (cible)

Hub sur instance SEDANA dédiée. Tenants avec `backend_url`. Forward signé vers chaque client.

```
Webhook → hub → HTTP POST client → réponses JSON → hub → Cloud API send
```

## Responsabilités par composant

| Composant | Responsabilité |
|-----------|----------------|
| **360dialog** | BSP, clé API, webhook Meta, facturation |
| **Cloudflare Tunnel** | HTTPS public vers hub (`api-*.sedana.cc`) |
| **Hub webhook** | Vérification Meta, parsing payload `entry/changes/value` |
| **Session manager** | `wa_id`, `tenant_code`, état, TTL |
| **Tenant registry** | Codes clients, URLs, clés, actif/inactif |
| **Router** | Décide local vs forward |
| **Cloud client** | `POST /messages`, mark read |
| **Backend client** | Logique métier (réservation, support, etc.) |

## Flux message entrant (fédéré)

```mermaid
sequenceDiagram
    participant M as Meta
    participant H as Hub
    participant C as Client backend

    M->>H: POST webhook (messages[])
    H->>H: Parse from, text, message_id
    H->>H: parse_prefix / session.tenant
    alt Pas de tenant
        H-->>M: prompt identifiant
    else Tenant connu
        H->>C: POST /api/v1/whatsapp/incoming
        Note over H,C: X-API-Key, X-Tenant, X-Session-Id
        C-->>H: { messages: [{type,text}] }
        H->>M: POST /messages (Cloud API)
    end
```

## Séparation modules Odoo

| Module | Instance | Contenu |
|--------|----------|---------|
| `sedana_whatsapp_hub` | SEDANA | Webhook, tenants, sessions hub, router, portal |
| `sedana_whatsapp_client` | Chaque client | Endpoint incoming, bot métier léger |
| `sedana_baileys` | Déprécié prod | Baileys dev uniquement |
| `rossignol_booking` | Rossignol | Salles, réservations — **sans** 360dialog |

## Domaines sedana.cc (cible)

| Hostname | Service |
|----------|---------|
| `wa-api.sedana.cc` | Hub webhook + API admin |
| `wa-portal.sedana.cc` | Portal admin SEDANA |
| `api-rossignol.sedana.cc` | Backend Rossignol |
| `rossignol.sedana.cc` | Frontend Rossignol |
| `ws-rossignol.sedana.cc` | WebSocket créneaux |