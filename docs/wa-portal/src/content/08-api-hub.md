# API Hub SEDANA

## Webhook 360dialog / Meta

### `GET /api/v1/whatsapp/cloud/webhook`

Vérification abonnement Meta.

| Paramètre | Description |
|-----------|-------------|
| `hub.mode` | `subscribe` |
| `hub.verify_token` | Doit égaler `WHATSAPP_CLOUD_VERIFY_TOKEN` |
| `hub.challenge` | Retourné en plain text si OK |

**Réponse 200 :** corps = `challenge`

### `POST /api/v1/whatsapp/cloud/webhook`

Réception messages et statuts.

**Corps (extrait) :**

```json
{
  "entry": [{
    "changes": [{
      "value": {
        "messages": [{
          "from": "22892146591",
          "id": "wamid.xxx",
          "type": "text",
          "text": { "body": "ROSSIGNOL MENU" }
        }]
      }
    }]
  }]
}
```

**Traitement :**

1. Parser `messages[]` et `statuses[]`
2. Logger statuts `failed`
3. `mark_read(message_id)` si `wamid.*`
4. Router vers tenant / forward
5. Envoyer réponses via Cloud API

**Réponse :** `{}` HTTP 200 (toujours — éviter retries Meta)

## API admin hub (à implémenter)

### `GET /api/v1/whatsapp/tenants`

Liste des tenants actifs (portal).

### `POST /api/v1/whatsapp/tenants`

Création tenant (admin SEDANA).

### `GET /api/v1/whatsapp/sessions`

Sessions actives (support).

### `POST /api/v1/whatsapp/webhook/register`

Enregistre webhook 360dialog (wrapper script).

```bash
./scripts/whatsapp-cloud-register-webhook.sh https://wa-api.sedana.cc
```

## Envoi sortant (Cloud API)

### Production — `POST https://waba-v2.360dialog.io/messages`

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

### Mark read

```json
{
  "messaging_product": "whatsapp",
  "status": "read",
  "message_id": "wamid.xxx"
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
| 200 | Webhook OK |
| 403 | Verify token invalide |
| 502 | Backend client injoignable (message user friendly) |