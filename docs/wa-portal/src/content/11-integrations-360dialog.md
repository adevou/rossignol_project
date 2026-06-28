# Intégration 360dialog / Meta

## Comptes

| Environnement | Usage | Base API |
|---------------|-------|----------|
| **Sandbox** | Dev, tests `START` | `waba-sandbox.360dialog.io` |
| **Production** | SEDANA WABA +228 70 42 21 48 | `waba-v2.360dialog.io` |

## Configuration production (SEDANA - juin 2026)

| Paramètre | Valeur |
|-----------|--------|
| Display Name | Sedana |
| WABA | Live |
| Channel Webhook URL | `https://wa-api.sedana.cc/api/v1/whatsapp/cloud/webhook` |
| Verify token | `rossignol-cloud` (ou `sedana-wa-hub` selon env) |
| API Key | Générée dans Channel Details - **hub uniquement** |
| Abonnement | Regular €49/mois |
| Limite | 2 000 users / 24h |

## Chaîne webhook (production)

```mermaid
flowchart LR
    M[360dialog / Meta] -->|POST webhook| CF[Cloudflare Tunnel]
    CF --> GW[dialog360-gateway :4310]
    GW -->|proxy| O[Odoo hub :8069]
    O -->|POST /messages| M
```

Le **gateway** vérifie le token GET et transmet le POST vers Odoo. Le port hôte **4310** pointe vers le gateway, pas directement vers Odoo.

## Enregistrement webhook

```bash
curl -X POST "https://waba-v2.360dialog.io/v1/configs/webhook" \
  -H "Content-Type: application/json" \
  -H "D360-API-KEY: ${WHATSAPP_CLOUD_API_KEY}" \
  -d '{"url": "https://wa-api.sedana.cc/api/v1/whatsapp/cloud/webhook"}'
```

Script projet :

```bash
./scripts/whatsapp-cloud-register-webhook.sh https://wa-api.sedana.cc
```

Ou via API admin hub :

```bash
curl -X POST "https://wa-api.sedana.cc/api/v1/whatsapp/webhook/register" \
  -H "X-API-Key: ${WA_HUB_ADMIN_API_KEY}"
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

Types traités par le hub : `text`, `interactive`, `button`, `location`.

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

Le hub logue `status === failed` dans `sedana.whatsapp.message.log`.

## Templates WABA

| Catégorie | Usage SEDANA WA Portal |
|-----------|------------------------|
| **Authentication** | OTP hors fenêtre 24h |
| **Utility** | Confirmation réservation, rappel RDV |
| **Marketing** | Promos Rossignol (opt-in requis) |

Création : 360dialog Hub → Templates → soumission Meta (24-48h).

## Checklist mise en production

- [x] Clé API production générée (hub)
- [x] Webhook HTTPS accessible (`wa-api.sedana.cc`)
- [x] Gateway `dialog360-gateway` opérationnel
- [x] `GET` verify token OK (`rossignol-cloud`)
- [x] Test `POST` message depuis téléphone **externe**
- [ ] Auto-recharge 360dialog activée
- [x] Clé **non** commitée dans git (`.env` uniquement)
- [x] Rossignol sans clé 360dialog (`migrate_clear_cloud_key.xml`)