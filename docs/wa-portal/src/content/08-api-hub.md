# API Hub SEDANA

Base URL production : `https://wa-api.sedana.cc`

## Webhook 360dialog / Meta

### `GET /api/v1/whatsapp/cloud/webhook`

Vérification abonnement Meta (via gateway ou Odoo direct).

| Paramètre | Description |
|-----------|-------------|
| `hub.mode` | `subscribe` |
| `hub.verify_token` | Doit égaler `WHATSAPP_CLOUD_VERIFY_TOKEN` (ex. `rossignol-cloud`) |
| `hub.challenge` | Retourné en plain text si OK |

**Réponse 200 :** corps = `challenge`

### `POST /api/v1/whatsapp/cloud/webhook`

Réception messages et statuts.

**Traitement (ordre) :**

1. Parser `messages[]` et `statuses[]`
2. Logger statuts `failed`
3. `mark_read(message_id)` si `wamid.*`
4. Consentement → langue → routage → forward
5. Envoyer réponses via Cloud API (`skip_window_check`, `skip_consent_check` sur réponses webhook)

**Réponse :** `{}` HTTP 200 (toujours - éviter retries Meta)

Types entrants supportés : `text`, `interactive`, `button`, `location`.

## Santé

### `GET /api/v1/whatsapp/health`

Sans authentification.

```json
{
  "success": true,
  "data": {
    "service": "sedana-wa-hub",
    "cloud_enabled": true,
    "cloud_api_base": "https://waba-v2.360dialog.io",
    "active_tenants": 3,
    "active_sessions": 2
  }
}
```

## API admin hub

Authentification : header `X-API-Key` = `WA_HUB_ADMIN_API_KEY`.

### `GET /api/v1/whatsapp/tenants`

Liste des tenants (code, liens, statut backend, clés actives).

### `POST /api/v1/whatsapp/tenants`

Création tenant + liens optionnels.

```json
{
  "code": "ZENA",
  "name": "BusinessChat ZENA",
  "backend_url": "https://api-zena.sedana.cc",
  "active": true,
  "links": [
    { "key": "chat", "label": "Chat", "url": "https://zena.sedana.cc" }
  ]
}
```

### `GET /api/v1/whatsapp/tenants/<code>/backend-keys`

Clés API actives pour synchronisation vers un backend client (script `sync-rossignol-hub-key.sh`).

### `GET /api/v1/whatsapp/sessions`

Sessions actives (téléphone masqué, tenant, état). Filtre optionnel `?tenant_code=ROSSIGNOL`.

### `POST /api/v1/whatsapp/webhook/register`

Enregistre le webhook 360dialog vers `PUBLIC_WA_API_URL`.

```bash
./scripts/whatsapp-cloud-register-webhook.sh https://wa-api.sedana.cc
```

## API backends fédérés (hub → client et client → hub)

Authentification : `X-API-Key` + `X-Tenant-Code` (clé tenant).

### `POST /api/v1/whatsapp/outbound`

Envoi proactif depuis un backend client via le hub.

```json
{
  "phone": "+22892146591",
  "messages": [
    { "type": "text", "text": "Votre réservation est confirmée." }
  ]
}
```

Contrôles actifs : consentement, fenêtre 24h. Erreur `422` si fenêtre fermée (`SERVICE_WINDOW_CLOSED`).

### `GET /api/v1/whatsapp/messaging-window?phone=+22892146591`

État fenêtre service 24h :

```json
{
  "window_state": "open",
  "window_open_until": "2026-06-26T14:30:00",
  "hours_remaining": 18.5,
  "can_send_service_message": true,
  "requires_template": false
}
```

### `GET /api/v1/plus/otp/subscription`

Statut abonnement OTP PLUS pour le tenant.

### `GET /api/v1/plus/payment/subscription`

Configuration paiement PLUS (mode `hub` ou `client`).

## Pages web publiques (`wa-portal.sedana.cc`)

Servies par le hub Odoo, exposées via tunnel :

| Chemin | Méthodes | Rôle |
|--------|----------|------|
| `/wa/consent` | GET | Page acceptation CGU |
| `/wa/consent/api/context` | GET | Contexte consentement (`?t=token`) |
| `/wa/consent/api/accept` | POST | Acceptation CGU |
| `/wa/services` | GET | Accueil portal PLUS (PWA) |
| `/wa/services/list` | GET | Liste clients numérotée |
| `/wa/services/api` | GET | Données JSON portal |
| `/wa/otp` | GET | Vérification OTP |
| `/wa/otp/api/context` | GET | Contexte OTP |
| `/wa/otp/api/verify` | POST | Vérification code |
| `/wa/payment` | GET | Paiement PayGate |
| `/wa/payment/api/initiate` | POST | Initier paiement |

## Envoi sortant (Cloud API direct)

### Production - `POST https://waba-v2.360dialog.io/messages`

```json
{
  "messaging_product": "whatsapp",
  "recipient_type": "individual",
  "to": "22892146591",
  "type": "text",
  "text": {
    "preview_url": false,
    "body": "Message du bot"
  }
}
```

### Template (hors fenêtre 24h)

```json
{
  "messaging_product": "whatsapp",
  "to": "22892146591",
  "type": "template",
  "template": {
    "name": "otp_verification",
    "language": { "code": "fr" },
    "components": []
  }
}
```

## Codes HTTP internes

| Code | Cas |
|------|-----|
| 200 | Webhook OK, succès API |
| 401 | Clé API invalide |
| 403 | Verify token invalide |
| 404 | Tenant / token inconnu |
| 422 | Fenêtre 24h fermée (outbound) |
| 502 | Backend client injoignable ou échec Cloud API |