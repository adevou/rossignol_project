# Guide développeur

## Démarrage rapide

```bash
# 1. Stack
docker compose --profile tunnel up -d web cloudflared

# 2. Docs WA Portal
docker compose up -d wa-portal-docs
open http://localhost:5174

# 3. Test WhatsApp (téléphone ≠ numéro WABA)
# Envoyer : ROSSIGNOL MENU
```

## Arborescence code (pilote → hub)

```
addons/sedana_baileys/          # → migrera vers sedana_whatsapp_hub + client
├── controllers/
│   ├── cloud_webhook.py        # Webhook 360dialog
│   └── webhook.py              # Baileys (legacy)
├── models/
│   ├── whatsapp_bot.py         # Logique bot + préfixe tenant
│   ├── whatsapp_tenant.py      # Registre clients
│   ├── whatsapp_session.py     # Session + tenant_code
│   ├── whatsapp_outbound.py    # Envoi unifié Cloud/Baileys
│   └── cloud_client.py         # API waba-v2 /messages
scripts/
├── setup-cloudflare-tunnel.sh
└── whatsapp-cloud-register-webhook.sh
services/cloudflared/           # Entrypoint tunnel
docs/wa-portal/                 # Ce portail
```

## Ajouter un nouveau client

1. Créer enregistrement `sedana.whatsapp.tenant` :

```python
env['sedana.whatsapp.tenant'].create({
    'code': 'AYAEL',
    'name': 'AYAEL Services',
    'backend_url': 'https://api-ayael.sedana.cc',
    'booking_url': 'https://ayael.sedana.cc',
    'active': True,
})
```

2. Déployer backend avec `POST /api/v1/whatsapp/incoming`
3. Tester : `AYAEL MENU` depuis WhatsApp

## Implémenter GLOBAL MENU

Dans `whatsapp_bot.handle_incoming` **avant** `parse_prefix` :

```python
if body_lower in ('global menu', 'global', 'menu global'):
    session.cancel()
    session.write({'tenant_code': False})
    return [self._msg_text(self._global_menu_text())]
```

## Implémenter forward fédéré

```python
def _forward_to_backend(self, tenant, phone, text, message_id):
    url = f"{tenant.backend_url.rstrip('/')}/api/v1/whatsapp/incoming"
    payload = {
        'phone': phone, 'text': text, 'tenant_code': tenant.code,
        'channel': 'cloud', 'message_id': message_id,
    }
    # urllib POST + X-API-Key: tenant.backend_api_key
```

## Tests manuels

| Test | Commande | Attendu |
|------|----------|---------|
| Sans tenant | `MENU` | Identifiant requis |
| Sélection | `ROSSIGNOL MENU` | Menu Rossignol |
| Session | `RESERVER` | OTP / salles |
| Reset | `GLOBAL MENU` | Menu global |
| Mauvais code | `FOO MENU` | Identifiant requis |

## Logs utiles

```bash
docker compose logs web | grep "WhatsApp Cloud"
```

## Pièges connus

| Problème | Solution |
|----------|----------|
| 400 Bad request envoi | Utiliser `/messages` en prod v2 |
| Pas de réponse | Ne pas tester depuis le numéro WABA |
| 301 Cloudflare | Vérifier Public Hostname tunnel |
| Sandbox vs prod | `WHATSAPP_CLOUD_API_BASE` correct |