# Portal admin SEDANA

## Objectif

Interface pour **SEDANA Ops** - gestion multi-client WhatsApp sans accès shell. Deux surfaces :

| Surface | URL | Technologie |
|---------|-----|-------------|
| **Odoo backend** | `wa-api.sedana.cc` (menus Odoo) | Vues `sedana_whatsapp_hub` |
| **Portal public PWA** | `wa-portal.sedana.cc/wa/services` | Controllers hub (`services_page.py`) |

## Écrans Odoo (menu Gestion clients WA)

### Clients WhatsApp (tenants)

| Champ | Validation |
|-------|------------|
| Code | `[A-Z0-9_]{2,32}` unique |
| Nom | Requis |
| Backend URL | HTTPS (vide = hub-local, ex. METEO) |
| Clés API | `tenant_api_key` (multi-clés, rotation) |
| Liens (`tenant_link`) | URLs dynamiques par client |
| `plus_payment_mode` | `client` ou `hub` |
| Actif | Checkbox |
| Séquence menu | Entier |

Actions :

- Tester connectivité backend
- Gérer logos portal (`logo_url`)

### Consentements CGU

| Colonne | Description |
|---------|-------------|
| Téléphone | Numéro masqué |
| État | `pending` / `accepted` / `suspended` |
| Accepté le | Timestamp |
| Version CGU | `terms_version` |

Configuration : **Configuration Cloud API** → `enforce_consent`.

### Fenêtres service 24h

| Colonne | Description |
|---------|-------------|
| Téléphone | Numéro |
| État | `open` / `closed` |
| Ouverte jusqu'à | `window_open_until` |
| Dernier entrant | `last_inbound_at` |
| Envois bloqués | Compteur |

Configuration : `enforce_service_window` (ICP).

### Sessions (support)

| Colonne | Description |
|---------|-------------|
| Téléphone | Masqué partiellement |
| Tenant | Code actif |
| Langue | `fr` / `en` |
| État hub | `idle`, `routed`… |
| État client | `client_session_state` (métier) |
| Dernière activité | Timestamp |

### Journal messages

Inbound / outbound / erreurs Meta par tenant.

### Configuration Cloud API

- Clé 360dialog (`D360-API-KEY`)
- Verify token webhook
- Consentement (`enforce_consent`)
- Fenêtre 24h (`enforce_service_window`)
- Tier Meta messaging

### Webhook & API Cloud

| Action | Description |
|--------|-------------|
| Afficher URL webhook | `https://wa-api.sedana.cc/api/v1/whatsapp/cloud/webhook` |
| Enregistrer webhook | API admin ou script shell |
| Vérifier santé | `GET /api/v1/whatsapp/health` |

## Portal public PWA (`/wa/services`)

| Page | Rôle |
|------|------|
| `/wa/services` | Accueil SEDANA PLUS, hero, contact |
| `/wa/services/list` | Liste numérotée des clients actifs |
| `/wa/consent` | Acceptation CGU (lien depuis WhatsApp) |
| `/wa/otp` | Vérification OTP (proxy backend) |
| `/wa/payment` | Paiement PayGate (hub ou client) |

Assets PWA : `manifest.webmanifest`, `sw.js` (cache `/wa/*`).

## API admin REST

Authentification `X-API-Key` = `WA_HUB_ADMIN_API_KEY` :

- `GET /api/v1/whatsapp/tenants`
- `POST /api/v1/whatsapp/tenants`
- `GET /api/v1/whatsapp/tenants/<code>/backend-keys`
- `GET /api/v1/whatsapp/sessions`
- `POST /api/v1/whatsapp/webhook/register`

Voir [API Hub SEDANA](/doc/08-api-hub).

## Rôles Odoo

| Rôle | Permissions |
|------|-------------|
| `sedana_wa_admin` | CRUD tenants, webhook, logs, consentements |
| `sedana_wa_support` | Lecture sessions + logs |
| `client_viewer` | Stats son tenant uniquement (phase 3) |

## Notifications admin

| Événement | Canal |
|-----------|-------|
| Formulaire contact PLUS | Discord webhook (`DISCORD_PLUS_CONTACT_WEBHOOK_URL`) |
| Backend down | Email SEDANA (phase 2) |
| Solde 360dialog bas | Email (auto-recharge) |
| Pic erreurs 400/502 | Slack / email (phase 2) |