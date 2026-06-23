# Sécurité

## Surface d'attaque

| Surface | Risque | Mitigation |
|---------|--------|------------|
| Webhook public | Spoofing | Verify token GET ; HTTPS only |
| API Cloud key | Fuite = envoi messages | `.env`, ICP Odoo, rotation |
| Forward hub→client | Appel non autorisé | `X-API-Key` par tenant |
| Session hijack | Faible (lié au wa_id) | Pas de données sensibles en session hub |
| Portal admin | Élévation | Auth Odoo + groupe SEDANA |

## Secrets

| Secret | Stockage | Rotation |
|--------|----------|----------|
| `D360-API-KEY` | Hub `.env` + `ir.config_parameter` | 360dialog regenerate |
| `CLOUDFLARE_TUNNEL_TOKEN` | `.env` | Cloudflare dashboard |
| `WHATSAPP_CLOUD_VERIFY_TOKEN` | Config hub | À la demande |
| `backend_api_key` (tenant) | Portal / ICP chiffré | Par client |

## Webhook Meta

- Répondre **200** rapidement (< 20 s)
- Ne pas exposer stack traces dans la réponse
- Valider `hub.verify_token` sur GET
- Optionnel phase 2 : signature `X-Hub-Signature-256`

## Communication inter-services

```
Hub ──HTTPS──► Client backend
     Headers: X-API-Key, X-Tenant-Code
     Timeout: 30s
     Retry: 0 (éviter double réponse WhatsApp)
```

## Données personnelles

| Donnée | Rétention suggérée |
|--------|-------------------|
| Numéro `wa_id` | Durée session + logs 90j |
| Contenu messages | Logs 90j (support) |
| OTP | Hash seulement (existant) |

Conformité : politique de confidentialité SEDANA + accords clients (Rossignol, etc.).

## Hardening production

- Désactiver Baileys (`BAILEYS_ENABLED=false`)
- CORS restrictif sur APIs client
- Rate limiting Nginx / Cloudflare sur `/api/v1/whatsapp/*`
- Monitoring alertes : échecs Cloud API > seuil
- Pas de numéro WABA pour tests manuels sortants