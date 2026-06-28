# API clients métier

Chaque backend client expose un endpoint **entrant** appelé par le hub SEDANA (mode fédéré).

Implémentation Rossignol : `addons/sedana_baileys/controllers/incoming.py`

## `POST /api/v1/whatsapp/incoming`

### Headers

| Header | Obligatoire | Description |
|--------|-------------|-------------|
| `Content-Type` | Oui | `application/json` |
| `X-API-Key` | Oui | Clé partagée hub ↔ client |
| `X-Tenant-Code` | Oui | Ex. `ROSSIGNOL` |
| `X-Hub-Lang` | Non | Langue hub (`fr` / `en`) - prioritaire sur champ `lang` |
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
  "lang": "fr",
  "location": {
    "latitude": 6.1319,
    "longitude": 1.2228,
    "name": "Lomé",
    "address": "..."
  },
  "raw": { }
}
```

| Champ | Description |
|-------|-------------|
| `phone` | Numéro normalisé utilisateur |
| `text` | Texte après extraction préfixe tenant |
| `lang` | Langue session hub (`fr` / `en`) |
| `location` | Position partagée WhatsApp (type `location`) |
| `channel` | `cloud` |
| `tenant_code` | Client actif |
| `message_id` | ID Meta (optionnel) |
| `raw` | Payload webhook original (debug) |

> Si `text` vide mais `location` présent → traitement `handle_client_location` (ex. itinéraire Rossignol, option *4 - Visit Rossignol*).

### Réponse succès

```json
{
  "success": true,
  "data": {
    "handled": true,
    "messages": [
      { "type": "text", "text": "Choisissez votre salle :\n1. VIP..." },
      { "type": "interactive_location_request", "body": "Partagez votre position…" },
      { "type": "location", "latitude": 6.13, "longitude": 1.22, "name": "Rossignol" }
    ],
    "session_state": "choose_salle",
    "tenant_code": "ROSSIGNOL",
    "release_hub_tenant": false
  }
}
```

### `release_hub_tenant`

| Valeur | Effet hub |
|--------|-----------|
| `false` | Le hub conserve `tenant_code` en session |
| `true` | Le hub libère le tenant (retour état sans client actif) |

Utilisé quand le backend termine un parcours et veut que l'utilisateur repasse par le menu PLUS.

### Réponse erreur

```json
{
  "success": false,
  "error": "Non autorisé",
  "code": "UNAUTHORIZED"
}
```

## Contrat messages (réponse → hub)

| type | Champs | Support hub |
|------|--------|-------------|
| `text` | `text` | ✅ |
| `image` | `image_url`, `caption` | ✅ |
| `location` | `latitude`, `longitude`, `name`, `address` | ✅ |
| `interactive` | `body`, `buttons` | ✅ |
| `interactive_location_request` | `body` | ✅ |
| `template` | `template_name`, `params` | Phase 2 |

Le hub traduit ces objets en appels Cloud API 360dialog.

## Envoi proactif (client → hub)

Le backend **n'envoie plus** directement via 360dialog. Il appelle le hub :

### `POST https://wa-api.sedana.cc/api/v1/whatsapp/outbound`

Headers : `X-API-Key`, `X-Tenant-Code`

```json
{
  "phone": "+22892146591",
  "text": "Rappel : votre réservation est demain à 20h."
}
```

Ou format complet :

```json
{
  "phone": "+22892146591",
  "messages": [
    { "type": "image", "image_url": "https://…", "caption": "Votre salle" }
  ]
}
```

### Consultation fenêtre 24h

```bash
curl "https://wa-api.sedana.cc/api/v1/whatsapp/messaging-window?phone=%2B22892146591" \
  -H "X-API-Key: ${ROSSIGNOL_BACKEND_API_KEY}" \
  -H "X-Tenant-Code: ROSSIGNOL"
```

## Sécurité inter-services

| Mesure | Description |
|--------|-------------|
| Clé API par tenant | Rotation via hub (`tenant_api_key`) |
| HTTPS obligatoire | Tunnel Cloudflare |
| Timeout | 30 s max (forward hub → client) |
| Idempotence | `message_id` déduplication (phase 2) |

## Exemple forward (hub → Rossignol)

```bash
curl -X POST "https://api-rossignol.sedana.cc/api/v1/whatsapp/incoming" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: ${TENANT_BACKEND_KEY}" \
  -H "X-Tenant-Code: ROSSIGNOL" \
  -H "X-Hub-Lang: fr" \
  -d '{
    "phone": "+22892146591",
    "text": "RESERVER",
    "channel": "cloud",
    "tenant_code": "ROSSIGNOL",
    "lang": "fr"
  }'
```