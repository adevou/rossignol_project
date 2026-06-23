# API clients métier

Chaque backend client expose un endpoint **entrant** appelé par le hub SEDANA (mode fédéré).

## `POST /api/v1/whatsapp/incoming`

### Headers

| Header | Obligatoire | Description |
|--------|-------------|-------------|
| `Content-Type` | Oui | `application/json` |
| `X-API-Key` | Oui | Clé partagée hub ↔ client |
| `X-Tenant-Code` | Oui | Ex. `ROSSIGNOL` |
| `X-Session-Id` | Non | ID session hub pour corrélation |

### Corps requête

```json
{
  "phone": "+22892146591",
  "text": "RESERVER",
  "jid": null,
  "channel": "cloud",
  "tenant_code": "ROSSIGNOL",
  "message_id": "wamid.HBgL...",
  "raw": { }
}
```

| Champ | Description |
|-------|-------------|
| `phone` | Numéro normalisé utilisateur |
| `text` | Texte après extraction préfixe tenant |
| `channel` | `cloud` ou `baileys` |
| `tenant_code` | Client actif |
| `message_id` | ID Meta (optionnel) |
| `raw` | Payload webhook original (debug) |

### Réponse succès

```json
{
  "success": true,
  "data": {
    "handled": true,
    "messages": [
      { "type": "text", "text": "Choisissez votre salle :\n1. VIP..." }
    ],
    "session_state": "choose_salle",
    "tenant_code": "ROSSIGNOL"
  }
}
```

### Réponse erreur

```json
{
  "success": false,
  "error": "OTP invalid",
  "code": "OTP_INVALID"
}
```

## Contrat messages

| type | Champs | Support hub v1 |
|------|--------|----------------|
| `text` | `text` | Oui |
| `image` | `image_url`, `caption` | Baileys / phase 2 |
| `template` | `template_name`, `params` | Phase 2 |

## Implémentation Rossignol (actuelle)

Route existante (Baileys) — à aligner :

```
POST /api/v1/baileys/incoming
```

**Cible unifiée :**

```
POST /api/v1/whatsapp/incoming
```

Logique : `sedana.whatsapp.bot.handle_incoming(phone, text, channel, tenant)`.

## Sécurité inter-services

| Mesure | Description |
|--------|-------------|
| Clé API par tenant | Rotation depuis portal |
| HTTPS obligatoire | Tunnel Cloudflare |
| Allowlist IP | Optionnel (egress hub fixe) |
| Timeout | 30 s max |
| Idempotence | `message_id` déduplication (phase 2) |

## Exemple forward (hub → Rossignol)

```bash
curl -X POST "https://api-rossignol.sedana.cc/api/v1/whatsapp/incoming" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: ${TENANT_BACKEND_KEY}" \
  -H "X-Tenant-Code: ROSSIGNOL" \
  -d '{
    "phone": "+22892146591",
    "text": "RESERVER",
    "channel": "cloud",
    "tenant_code": "ROSSIGNOL"
  }'
```