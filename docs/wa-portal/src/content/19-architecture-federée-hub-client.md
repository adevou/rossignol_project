# Architecture fédérée - Hub SEDANA & backends clients

> **État juin 2026** : architecture fédérée **déployée en production**. Le hub `sedana_whatsapp_hub` (v16.0.1.21) route vers Rossignol, ZENA et METEO. Le parcours Rossignol est **gelé** côté client (`sedana_baileys`).

## 1. Problème résolu

Le pilote monorepo (`sedana_baileys` + `rossignol_booking` sur le même Odoo) mélangeait hub et logique métier. Aujourd'hui :

| Couche | Avant (pilote) | Maintenant (fédéré) |
|--------|----------------|---------------------|
| Webhook Meta | Sur Rossignol | Sur hub via gateway |
| Config 360dialog | Rossignol | Hub uniquement |
| Bot réservation | Hub + Rossignol | Rossignol seul |
| Multi-client | Code en dur | Tenants dynamiques (ROSSIGNOL, ZENA, METEO) |
| Consentement / langue | Absent | Hub (avant routage) |

## 2. Stacks en production

```mermaid
flowchart TB
    subgraph Meta["Meta / 360dialog"]
        WABA[WABA SEDANA +228 70 42 21 48]
    end

    subgraph HubStack["Stack wa-hub-sedana"]
        GW[dialog360-gateway :4310]
        HCF[wa-api.sedana.cc]
        HOdoo[Odoo sedana_whatsapp_hub v16.0.1.21]
        HPortal[wa-portal.sedana.cc /wa/*]
    end

    subgraph RossStack["Stack Rossignol"]
        RCF[api-rossignol.sedana.cc]
        ROdoo[Odoo sedana_baileys v16.0.4.18]
        RFE[rossignol.sedana.cc]
    end

    subgraph ZenaStack["Stack ZENA"]
        ZCF[:9610]
    end

    WABA --> GW --> HCF --> HOdoo
    HOdoo --> HPortal
    HOdoo -->|forward| RCF --> ROdoo
    HOdoo -->|forward| ZCF
    HOdoo -->|local| METEO[plus_weather_wa]
```

### Règle d'or

| Stack | Contient | Ne contient pas |
|-------|----------|-----------------|
| **WA-Hub SEDANA** | Webhook, gateway, consent, langue, PLUS, forward, outbound, portal, METEO | Salles, OTP métier, bot réservation |
| **Client (Rossignol)** | Bot réservation, OTP, PayGate, `rossignol_booking` | Clé 360dialog, webhook Meta |
| **Client (ZENA)** | Bot ZENA | Idem |
| **METEO** | `plus_weather_wa` sur le hub | Backend externe |

## 3. Modules Odoo

### `sedana_whatsapp_hub` - instance SEDANA (déployé)

```
addons/sedana_whatsapp_hub/
├── controllers/
│   ├── cloud_webhook.py
│   ├── consent_page.py          # /wa/consent
│   ├── services_page.py         # /wa/services (PWA)
│   ├── otp_page.py, payment_page.py
│   ├── admin_api.py             # tenants, sessions, health
│   └── backend_api.py           # outbound, messaging-window
├── models/
│   ├── whatsapp_tenant.py       # + tenant_link, tenant_api_key
│   ├── whatsapp_consent.py
│   ├── whatsapp_session.py      # session légère (lang, tenant)
│   ├── whatsapp_messaging_window.py
│   ├── whatsapp_router.py       # consent → langue → PLUS → forward
│   ├── cloud_client.py
│   └── whatsapp_outbound.py
└── views/                       # Portal CRUD + consent + fenêtres 24h
```

**Dépendances** : `base`, `web`, `sedana_link_owl`, `sedana_paygate`.

### `sedana_baileys` - client Rossignol (déployé)

Joue le rôle client fédéré sans scission complète :

```
addons/sedana_baileys/
├── controllers/incoming.py      # POST /api/v1/whatsapp/incoming
├── models/whatsapp_bot.py       # parcours réservation gelé
├── models/whatsapp_session.py   # états choose_salle…
├── models/hub_client.py         # appels outbound vers hub
└── models/wa_i18n.py            # bilingue FR/EN
```

**Pas de** webhook Cloud, **pas de** clé 360dialog.

### Évolution cible (non bloquante)

- `sedana_whatsapp_client` (générique)
- `rossignol_whatsapp` (extraction bot)
- `sedana_baileys` déprécié

## 4. Modèle de données hub

### Tenant - identité & routage

| Champ | Description |
|-------|-------------|
| `code` | `ROSSIGNOL`, `ZENA`, `METEO` |
| `backend_url` | `https://api-rossignol.sedana.cc` (vide = hub-local) |
| `tenant_api_key` | Clés forward (multi-clés, rotation) |
| `plus_payment_mode` | `client` / `hub` |

URLs métier via **`sedana.whatsapp.tenant.link`** (remplace `booking_url` / `payment_url`).

### Consentement

| Champ | Description |
|-------|-------------|
| `phone` | Numéro |
| `state` | `pending` / `accepted` / `suspended` |
| `token` | Lien `/wa/consent?t=…` |

### Session hub (légère)

| Champ | Hub | Client Rossignol |
|-------|-----|------------------|
| `phone` | ✓ | ✓ |
| `lang` | ✓ (`fr`/`en`) | ✓ |
| `tenant_code` | ✓ | ✓ |
| `state` | `idle`, `routed` | `choose_salle`, `recap`… |

## 5. Flux messages (production)

### 5.1 Entrant

```mermaid
sequenceDiagram
    participant U as Utilisateur
    participant M as 360dialog
    participant GW as Gateway
    participant H as Hub SEDANA
    participant C as Backend client

    U->>M: message WhatsApp
    M->>GW: POST webhook
    GW->>H: proxy POST
    H->>H: Consentement OK ?
    H->>H: Langue définie ?
    H->>H: record_inbound (fenêtre 24h)
    alt PLUS ou pas de tenant
        H-->>U: menu SEDANA PLUS
    else Tenant connu
        H->>C: POST /api/v1/whatsapp/incoming
        Note over H,C: X-API-Key, X-Tenant-Code, X-Hub-Lang
        C->>C: Bot métier
        C-->>H: { messages, release_hub_tenant }
        H->>M: POST /messages
        M-->>U: réponses
    end
```

### 5.2 Contrat forward (inchangé + extensions)

**Request** `POST {backend_url}/api/v1/whatsapp/incoming`

```json
{
  "phone": "+22870123456",
  "text": "1",
  "lang": "fr",
  "channel": "cloud",
  "tenant_code": "ROSSIGNOL",
  "message_id": "wamid.xxx",
  "location": { "latitude": 6.13, "longitude": 1.22 }
}
```

**Headers** : `X-API-Key`, `X-Tenant-Code`, `X-Hub-Lang`

**Response**

```json
{
  "success": true,
  "data": {
    "messages": [{ "type": "text", "text": "Choisissez une salle…" }],
    "session_state": "choose_salle",
    "release_hub_tenant": false
  }
}
```

### 5.3 Outbound proactif (client → hub)

```
POST https://wa-api.sedana.cc/api/v1/whatsapp/outbound
```

Garde-fous : consentement + fenêtre 24h.

## 6. Domaines sedana.cc

| Hostname | Stack | Rôle |
|----------|-------|------|
| `wa-api.sedana.cc` | Hub | Webhook Meta (gateway) + API |
| `wa-portal.sedana.cc` | Hub | Portal `/wa/*` |
| `api-rossignol.sedana.cc` | Rossignol | Incoming hub + API booking |
| `rossignol.sedana.cc` | Rossignol | Frontend Next.js |

## 7. Critères d'acceptation

- [x] Hub Odoo déployé seul, sans `rossignol_booking`
- [x] Rossignol reçoit forward hub, parcours réservation identique
- [x] Tenants ROSSIGNOL, ZENA, METEO actifs
- [x] `tenant_link` remplace `booking_url` / `payment_url`
- [x] PLUS liste les tenants dynamiquement
- [x] Consentement CGU avant routage
- [x] Langue FR/EN transmise au client
- [x] Rossignol sans clé `WHATSAPP_CLOUD_API_KEY`
- [ ] Nouveau tenant ajouté via portal sans modifier le code hub (validé pour ZENA/METEO)
- [ ] Scission `rossignol_whatsapp` (backlog)

## 8. Risques & mitigations

| Risque | Mitigation |
|--------|------------|
| Latence forward (+1 hop) | Timeout 30s, même région VPS |
| Session désync hub/client | `tenant_code` + `release_hub_tenant` |
| Régression Rossignol | Tests E2E avant bascule webhook |
| Fenêtre 24h bloquante | `skip_window_check` sur webhook ; ICP configurable |
| Consentement bloquant | Migration numéros actifs ; page `/wa/consent` |

---

*Document v2.0 - Juin 2026 - Aligné production fédérée v16.0.1.21*