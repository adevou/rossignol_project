# Modules Odoo

## État actuel (pilote monorepo)

| Module | Rôle | Futur |
|--------|------|-------|
| `sedana_baileys` | Webhook + bot + tenants + Cloud API | Scinder |
| `rossignol_booking` | Métier réservation | Inchangé |

## Cible — scission modules

### `sedana_whatsapp_hub` (instance SEDANA)

| Composant | Fichiers cibles |
|-----------|-----------------|
| Webhook Cloud | `controllers/cloud_webhook.py` |
| Tenants | `models/whatsapp_tenant.py` |
| Sessions hub | `models/whatsapp_session_hub.py` |
| Router | `models/whatsapp_router.py` |
| Cloud client | `models/cloud_client.py` |
| Outbound | `models/whatsapp_outbound.py` |
| Portal views | `views/tenant_views.xml` |
| Logs | `models/whatsapp_message_log.py` |

**Ne contient pas** : logique salles, créneaux, paiement Rossignol.

### `sedana_whatsapp_client` (chaque client)

| Composant | Description |
|-----------|-------------|
| `controllers/incoming.py` | `POST /api/v1/whatsapp/incoming` |
| `models/bot.py` | Bot métier OU délégation au module métier |
| Dépendance | `rossignol_booking` (pour Rossignol) |

**Ne contient pas** : clé 360dialog, webhook Meta.

### `rossignol_booking`

- Retirer toute dépendance optionnelle WhatsApp Cloud
- Conserver intégration SEED SMS/Email OTP
- Notifications réservation via hub (phase 2)

## Modèles partagés

| Modèle | Hub | Client |
|--------|-----|--------|
| `sedana.whatsapp.tenant` | CRUD | Lecture seule (cache) |
| `sedana.whatsapp.session` | Session légère (tenant) | Session métier complète |
| `sedana.otp.verification` | — | Client |

## Versioning

| Module | Version actuelle |
|--------|------------------|
| `sedana_baileys` | 16.0.2.12.0 |
| `rossignol_booking` | 1.0.0 |

## Migration pilote → fédéré

1. Extraire `cloud_webhook` + `cloud_client` → hub
2. Ajouter `backend_url` sur tenant
3. Déplacer `whatsapp_bot` réservation → client Rossignol
4. Hub : router + global menu
5. Retirer `WHATSAPP_CLOUD_*` du compose Rossignol seul
6. Documenter clés par tenant dans portal