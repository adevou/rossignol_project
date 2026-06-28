# Modèle de données

## Vue entités (hub - juin 2026)

```mermaid
erDiagram
    WHATSAPP_TENANT ||--o{ TENANT_LINK : liens
    WHATSAPP_TENANT ||--o{ TENANT_API_KEY : cles
    WHATSAPP_TENANT ||--o{ WHATSAPP_SESSION : route
    WHATSAPP_CONSENT ||--|| WHATSAPP_SESSION : phone
    WHATSAPP_MESSAGING_WINDOW ||--|| WHATSAPP_SESSION : phone
    WHATSAPP_TENANT {
        string code PK
        string name
        string backend_url
        string backend_api_key
        bool active
        int sequence
    }
    WHATSAPP_SESSION {
        string phone
        string tenant_code
        string lang
        string hub_session_id
        string state
    }
    WHATSAPP_CONSENT {
        string phone PK
        string state
        datetime accepted_at
    }
    WHATSAPP_MESSAGING_WINDOW {
        string phone PK
        datetime window_open_until
        string window_state
    }
```

## `sedana.whatsapp.tenant`

| Champ | Type | Description |
|-------|------|-------------|
| `code` | Char | `ROSSIGNOL`, `ZENA`, `METEO` - unique |
| `name` | Char | Nom affiché |
| `sequence` | Integer | Ordre menu PLUS / portal |
| `active` | Boolean | Visible menu |
| `backend_url` | Char | Base API forward |
| `backend_api_key` | Char | Clé (legacy - préférer `tenant_api_key`) |
| `logo_url` | Char | Logo portal |
| `plus_payment_mode` | Selection | `client` / `hub` |

URLs métier : via **`sedana.whatsapp.tenant.link`** (plus de `booking_url` fixe sur le tenant).

## `sedana.whatsapp.tenant.link`

| Champ | Description |
|-------|-------------|
| `tenant_id` | Client |
| `key` | `reservation`, `payment`… |
| `label` | Texte affiché |
| `url` | URL HTTPS |
| `show_in_wa_menu` | Visible menu WhatsApp |
| `sequence` | Ordre |

## `sedana.whatsapp.tenant.api_key`

Clés forward rotatives par tenant (`get_forward_api_key()`).

## `sedana.whatsapp.session` (hub)

| Champ | Type | Description |
|-------|------|-------------|
| `phone` | Char | Numéro normalisé |
| `tenant_code` | Char | Client actif |
| `lang` | Selection | `fr` / `en` |
| `hub_session_id` | Char | UUID hub |
| `pending_inbound` | Char | Message en attente (langue) |
| `client_session_state` | Char | État renvoyé par backend |
| `state` | Selection | `idle`, `tenant_bound`, `completed` |
| `message_channel` | Selection | `cloud` / `baileys` |
| `last_activity` | Datetime | TTL 30 min |

## `sedana.whatsapp.consent`

| Champ | Description |
|-------|-------------|
| `phone` | Unique |
| `state` | `pending`, `accepted`, `suspended` |
| `consent_token` | Jeton page `/wa/consent` |
| `terms_version` | Version CGU acceptée |
| `accepted_at` / `suspended_at` | Horodatage |
| `inbound_blocked_count` | Messages bloqués sans CGU |

## `sedana.whatsapp.messaging.window`

| Champ | Description |
|-------|-------------|
| `phone` | Unique |
| `window_open_until` | Fin fenêtre 24h |
| `window_state` | `open`, `closed`, `unknown` |
| `last_inbound_at` | Dernier message client |
| `business_initiated_count` | Templates / mois |
| `messaging_tier` | Plafond Meta (250, 1k…) |

## `sedana.whatsapp.message.log`

| Champ | Description |
|-------|-------------|
| `phone`, `tenant_code`, `direction` | Identifiant |
| `message_type` | `text`, `location`, `interactive_buttons`… |
| `body` | Contenu / aperçu |
| `wamid` | ID Meta |
| `error` | ex. `blocked_no_consent` |
| `session_id` | Lien session hub |

## Paramètres système (`ir.config_parameter`)

Préfixe hub : `sedana_whatsapp_hub.`

| Clé | Description |
|-----|-------------|
| `cloud_enabled` | Activer Cloud API |
| `cloud_api_key` | Clé 360dialog |
| `cloud_api_base` | `https://waba-v2.360dialog.io` |
| `cloud_verify_token` | Token webhook GET |
| `wa_api_url` | `https://wa-api.sedana.cc` |
| `wa_portal_url` | `https://wa-portal.sedana.cc` |
| `enforce_consent` | Exiger CGU (`true`) |
| `enforce_service_window` | Bloquer hors fenêtre 24h |
| `block_service_outside_window` | Durcir blocage |
| `messaging_tier` | `tier_250`, `tier_1k`… |
| `consent_terms_version` | ex. `2026-06` |
| `consent_terms_html` | HTML personnalisé CGU |
| `sedana_whatsapp.hub_admin_api_key` | API admin hub |

> Les clés `sedana_baileys.*` sont **legacy** (stack Rossignol pilote).

## Index & contraintes

| Contrainte | Table |
|------------|-------|
| `unique(phone)` | consent, messaging.window |
| `unique(code)` | tenant |
| Index `(phone, active)` | session |