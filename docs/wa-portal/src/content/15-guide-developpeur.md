# Guide développeur

## Démarrage rapide

### Hub (`wa-hub-sedana`)

```bash
cd wa-hub-sedana
cp config/env.development.template .env
docker compose up -d web db
docker compose --profile tunnel up -d cloudflared
```

### Rossignol (`rossignol-booking`)

```bash
cd rossignol-booking
docker compose up -d web frontend db redis
```

### Documentation

```bash
cd rossignol-booking
docker compose up -d wa-portal-docs
open http://localhost:5174
```

### Test WhatsApp (téléphone ≠ numéro WABA)

1. Premier message → consentement CGU (`/wa/consent`)
2. Choisir langue FR / EN
3. Envoyer `PLUS` → menu clients
4. Envoyer `ROSSIGNOL` ou `1` → bot réservation

## Arborescence code

### Hub (`wa-hub-sedana/addons/sedana_whatsapp_hub/`)

```
controllers/
├── cloud_webhook.py       # Webhook 360dialog
├── consent_page.py        # /wa/consent
├── services_page.py       # /wa/services (PWA)
├── admin_api.py           # API admin tenants/sessions
└── backend_api.py         # outbound, messaging-window
models/
├── whatsapp_router.py     # consent → langue → PLUS → forward
├── whatsapp_consent.py
├── whatsapp_tenant.py     # + tenant_link, tenant_api_key
├── whatsapp_messaging_window.py
├── cloud_client.py
└── whatsapp_outbound.py
```

### Client Rossignol (`rossignol-booking/addons/sedana_baileys/`)

```
controllers/incoming.py      # POST /api/v1/whatsapp/incoming
models/whatsapp_bot.py       # Bot réservation
models/hub_client.py         # Appels outbound vers hub
models/whatsapp_outbound.py  # Provider wa_hub
```

## Ajouter un nouveau client

### 1. Créer le tenant (Odoo hub ou API admin)

```bash
curl -X POST "https://wa-api.sedana.cc/api/v1/whatsapp/tenants" \
  -H "X-API-Key: ${WA_HUB_ADMIN_API_KEY}" \
  -H "Content-Type: application/json" \
  -d '{
    "code": "MONCLIENT",
    "name": "Mon Client",
    "backend_url": "https://api-monclient.sedana.cc",
    "active": true,
    "links": [
      { "key": "home", "label": "Accueil", "url": "https://monclient.sedana.cc" }
    ]
  }'
```

### 2. Générer et synchroniser la clé API

```bash
# Récupérer les clés
curl "https://wa-api.sedana.cc/api/v1/whatsapp/tenants/MONCLIENT/backend-keys" \
  -H "X-API-Key: ${WA_HUB_ADMIN_API_KEY}"

# Ou script Rossignol
./scripts/sync-rossignol-hub-key.sh
```

### 3. Déployer le backend avec `POST /api/v1/whatsapp/incoming`

### 4. Tester depuis WhatsApp

```
PLUS → sélectionner le client → MONCLIENT MENU
```

### Client hub-local (sans backend)

Exemple METEO : module `plus_weather_wa`, `backend_url` vide.

## Points d'extension clés

| Besoin | Fichier hub |
|--------|-------------|
| Nouvelle étape d'entrée | `whatsapp_router.py` |
| Message PLUS | `whatsapp_hub_menu.py`, `hub_i18n.py` |
| Page web publique | Nouveau controller `/wa/…` |
| Garde-fou envoi | `whatsapp_outbound.py`, `whatsapp_messaging_window.py` |

## Tests manuels

| Test | Commande | Attendu |
|------|----------|---------|
| Consentement | Premier message | Lien `/wa/consent` |
| Langue | Après consentement | Boutons FR / EN |
| Sans tenant | `MENU` | Menu PLUS ou identifiant requis |
| Sélection | `ROSSIGNOL MENU` | Menu Rossignol |
| Session | `RESERVER` | OTP / salles |
| Reset | `PLUS` | Menu global |
| Opt-out | `STOP` | Suspension |
| Mauvais code | `FOO MENU` | Identifiant requis |

## Logs utiles

```bash
# Hub
docker compose -f wa-hub-sedana/docker-compose.yml logs web | grep -i whatsapp

# Rossignol
docker compose logs web | grep -i whatsapp
```

## Santé

```bash
curl https://wa-api.sedana.cc/api/v1/whatsapp/health
curl https://api-rossignol.sedana.cc/api/v1/health
```

## Pièges connus

| Problème | Solution |
|----------|----------|
| Pas de réponse | Ne pas tester depuis le numéro WABA |
| Blocage consentement | Accepter CGU sur `/wa/consent` |
| « Fenêtre 24h fermée » | Vérifier `enforce_service_window` ; réponses webhook ont `skip_window_check` |
| 400 Bad request envoi | Utiliser `/messages` en prod v2 |
| Forward 401 | Synchroniser clé API (`sync-rossignol-hub-key.sh`) |
| Webhook 403 | Aligner verify token gateway + Odoo + 360dialog |
| 301 Cloudflare | Vérifier Public Hostname tunnel |

Voir aussi [Exploitation PLUS](/doc/20-exploitation-plus).