# Modèle de données

## Vue entités (hub)

```mermaid
erDiagram
    WHATSAPP_TENANT ||--o{ WHATSAPP_SESSION : "route vers"
    WHATSAPP_TENANT {
        string code PK "ROSSIGNOL"
        string name
        string backend_url
        string backend_api_key
        string booking_url
        string payment_url
        bool active
        int sequence
    }
    WHATSAPP_SESSION {
        string phone PK
        string tenant_code FK
        string state
        string message_channel
        datetime last_activity
        bool active
    }
    WHATSAPP_MESSAGE_LOG {
        int id PK
        string phone
        string tenant_code
        string direction
        text payload
        datetime create_date
    }
```

## `sedana.whatsapp.tenant` (implémenté — pilote)

| Champ | Type | Description |
|-------|------|-------------|
| `code` | Char | Identifiant unique (`ROSSIGNOL`) |
| `name` | Char | Nom affiché |
| `sequence` | Integer | Ordre menu global |
| `active` | Boolean | Visible dans menu |
| `booking_url` | Char | URL site client (menu) |
| `payment_url` | Char | URL paiement |
| `backend_url` | Char | **À ajouter** — base API forward |
| `backend_api_key` | Char | **À ajouter** — clé HMAC forward |

### Données seed (pilote)

| code | name | booking_url |
|------|------|-------------|
| `ROSSIGNOL` | Rossignol Karaoké | `https://rossignol.sedana.cc/reservation` |

## `sedana.whatsapp.session` (hub + client)

| Champ | Type | Description |
|-------|------|-------------|
| `phone` | Char | `wa_id` normalisé |
| `tenant_code` | Char | Client actif |
| `message_channel` | Selection | `cloud` / `baileys` |
| `state` | Selection | `idle`, `awaiting_otp`, `choose_salle`, … |
| `last_activity` | Datetime | TTL 30 min |
| `whatsapp_jid` | Char | JID Baileys (legacy) |
| `session_id` | Char | Hold créneaux (Rossignol) |

## `sedana.whatsapp.message.log` (à implémenter — hub)

| Champ | Type | Description |
|-------|------|-------------|
| `phone` | Char | Expéditeur / destinataire |
| `tenant_code` | Char | Nullable (menu global) |
| `direction` | Selection | `inbound` / `outbound` |
| `message_type` | Char | `text`, `template`, `status` |
| `body` | Text | Contenu ou JSON |
| `wamid` | Char | ID message Meta |
| `error` | Text | Erreur envoi éventuelle |

## Paramètres système (`ir.config_parameter`)

| Clé | Description |
|-----|-------------|
| `sedana_baileys.cloud_api_key` | Clé 360dialog hub |
| `sedana_baileys.cloud_api_base` | Base URL API |
| `sedana_baileys.cloud_enabled` | Activer Cloud API |
| `sedana_whatsapp.hub_mode` | `local` / `federated` |
| `sedana_whatsapp.global_menu_keyword` | `GLOBAL MENU` |

## Index & contraintes

| Contrainte | Table |
|------------|-------|
| `unique(code)` | `sedana.whatsapp.tenant` |
| Index `(phone, active)` | `sedana.whatsapp.session` |
| Index `(tenant_code, create_date)` | message log |