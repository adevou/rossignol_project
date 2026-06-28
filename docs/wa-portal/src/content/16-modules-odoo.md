# Modules Odoo

## État actuel (juin 2026)

Architecture **fédérée** : hub et clients sur stacks séparées.

### Stack hub (`wa-hub-sedana`)

| Module | Version | Rôle |
|--------|---------|------|
| `sedana_whatsapp_hub` | **16.0.1.21.0** | Hub principal : webhook, router, consent, langue, forward, outbound, portal |
| `sedana_whatsapp_hub_flow` | 16.0.1.0.1 | Éditeur OWL parcours PLUS |
| `plus_weather_wa` | 16.0.2.0.0 | Tenant METEO hub-local |
| `sedana_paygate` | - | Paiements PayGate hub |
| `sedana_link_owl` | - | Liens dynamiques |

### Stack Rossignol (`rossignol-booking`)

| Module | Version | Rôle |
|--------|---------|------|
| `sedana_baileys` | **16.0.4.18.0** | Client WA : incoming, bot réservation, OTP, outbound via hub |
| `rossignol_booking` | 1.0.0 | Métier réservation |
| `sedana_paygate` | - | Paiements client |

> `sedana_baileys` joue le rôle de **client fédéré** (`sedana_whatsapp_client` cible) sans scission complète du module.

## `sedana_whatsapp_hub` - composants

| Composant | Fichiers |
|-----------|----------|
| Webhook Cloud | `controllers/cloud_webhook.py` |
| Consentement | `models/whatsapp_consent.py`, `controllers/consent_page.py` |
| Router | `models/whatsapp_router.py` |
| Tenants + liens | `models/whatsapp_tenant.py`, `tenant_link.py`, `tenant_api_key.py` |
| Sessions hub | `models/whatsapp_session.py` |
| Fenêtre 24h | `models/whatsapp_messaging_window.py` |
| Cloud client | `models/cloud_client.py` |
| Outbound | `models/whatsapp_outbound.py` |
| Forward | `models/whatsapp_router.py` |
| API admin | `controllers/admin_api.py` |
| API backend | `controllers/backend_api.py` (outbound, messaging-window) |
| Portal PWA | `controllers/services_page.py`, `otp_page.py`, `payment_page.py` |
| i18n hub | `models/hub_i18n.py`, `whatsapp_hub_menu.py` |
| Logs | `models/whatsapp_message_log.py` |

**Ne contient pas** : logique salles, créneaux, bot réservation Rossignol.

## `sedana_baileys` - composants client

| Composant | Fichiers |
|-----------|----------|
| Incoming fédéré | `controllers/incoming.py` |
| Bot réservation | `models/whatsapp_bot.py` |
| Sessions métier | `models/whatsapp_session.py` |
| OTP | `models/otp_verification.py`, `otp_image.py` |
| Outbound via hub | `models/whatsapp_outbound.py` (provider `wa_hub`) |
| Client registry | `models/whatsapp_client.py` |
| i18n client | `models/wa_i18n.py` |
| Hub bridge | `models/hub_client.py` |

**Ne contient plus** : webhook Cloud direct, clé 360dialog (`migrate_clear_cloud_key.xml`).

## Modèles partagés (conceptuels)

| Modèle | Hub | Client |
|--------|-----|--------|
| `sedana.whatsapp.tenant` | CRUD complet | - |
| `sedana.whatsapp.client` | - | Registre local (ROSSIGNOL) |
| `sedana.whatsapp.session` | Session légère (lang, tenant) | Session métier (choose_salle…) |
| `sedana.whatsapp.consent` | Hub uniquement | - |
| `sedana.whatsapp.messaging.window` | Hub uniquement | Consulté via API |
| `sedana.otp.verification` | - | Client |

## Évolution cible (backlog)

| Module cible | Statut |
|--------------|--------|
| `sedana_whatsapp_client` (générique) | Partiellement couvert par `sedana_baileys` |
| `rossignol_whatsapp` (extraction bot) | Non fait - bot reste dans `sedana_baileys` |
| `sedana_baileys` déprécié | Actif en production Rossignol |

## Migration historique

1. ~~Pilote monorepo~~ → **fédéré** (juin 2026)
2. Hub déployé sur `wa-hub-sedana` avec gateway
3. Webhook Meta pointé vers `wa-api.sedana.cc`
4. Rossignol : `WHATSAPP_PROVIDER=wa_hub`
5. Consentement CGU v16.0.1.21
6. Correctif fenêtre 24h webhook v16.0.1.21