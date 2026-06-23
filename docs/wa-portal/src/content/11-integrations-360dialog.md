# Intégration 360dialog / Meta

## Comptes

| Environnement | Usage | Base API |
|---------------|-------|----------|
| **Sandbox** | Dev, tests `START` | `waba-sandbox.360dialog.io` |
| **Production** | SEDANA WABA +228 70 42 21 48 | `waba-v2.360dialog.io` |

## Configuration production (SEDANA)

| Paramètre | Valeur pilote |
|-----------|---------------|
| Display Name | Sedana |
| WABA | Live |
| Channel Webhook URL | `https://api-rossignol.sedana.cc/api/v1/whatsapp/cloud/webhook` |
| WABA Webhook URL | N/A (géré par 360dialog) |
| API Key | Générée dans Channel Details |
| Abonnement | Regular €49/mois |
| Limite | 2 000 users / 24h |

## Enregistrement webhook

```bash
curl -X POST "https://waba-v2.360dialog.io/v1/configs/webhook" \
  -H "Content-Type: application/json" \
  -H "D360-API-KEY: ${WHATSAPP_CLOUD_API_KEY}" \
  -d '{"url": "https://wa-api.sedana.cc/api/v1/whatsapp/cloud/webhook"}'
```

Script projet :

```bash
./scripts/whatsapp-cloud-register-webhook.sh https://api-rossignol.sedana.cc
```

## Différences sandbox / production

| Aspect | Sandbox | Production |
|--------|---------|------------|
| Endpoint send | `/v1/messages` | `/messages` |
| Numéro test | +55 11 4673-3492 | Numéro WABA client |
| Lien utilisateur | `START` au sandbox | Message direct au WABA |
| Facturation | Limitée | Meta rate card |

## Payload webhook entrant

Structure Meta standard :

```json
{
  "object": "whatsapp_business_account",
  "entry": [{
    "id": "WABA_ID",
    "changes": [{
      "field": "messages",
      "value": {
        "messaging_product": "whatsapp",
        "metadata": {
          "display_phone_number": "22870422148",
          "phone_number_id": "..."
        },
        "contacts": [{ "wa_id": "22892146591", "profile": { "name": "..." } }],
        "messages": [{ "from": "22892146591", "id": "wamid...", "type": "text", "text": { "body": "..." } }]
      }
    }]
  }]
}
```

## Statuts sortants

```json
{
  "statuses": [{
    "id": "wamid...",
    "status": "failed",
    "errors": [{ "code": 131047, "title": "..." }]
  }]
}
```

Le hub doit logger `status === failed` pour diagnostic.

## Templates WABA

| Catégorie | Usage SEDANA WA Portal |
|-----------|------------------------|
| **Authentication** | OTP hors fenêtre 24h |
| **Utility** | Confirmation réservation, rappel RDV |
| **Marketing** | Promos Rossignol (opt-in requis) |

Création : 360dialog Hub → Templates → soumission Meta (24–48h).

## Checklist mise en production

- [ ] Clé API production générée
- [ ] Webhook HTTPS accessible (Cloudflare Tunnel)
- [ ] `GET` verify token OK
- [ ] Test `POST` message depuis téléphone **externe**
- [ ] Auto-recharge 360dialog activée
- [ ] Clé **non** commitée dans git (`.env` uniquement)