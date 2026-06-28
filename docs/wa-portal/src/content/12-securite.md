# Sécurité

## Surface d'attaque

| Surface | Risque | Mitigation |
|---------|--------|------------|
| Webhook public | Spoofing | Verify token GET ; gateway ; HTTPS only |
| API Cloud key | Fuite = envoi messages | `.env`, ICP Odoo hub, rotation |
| Forward hub→client | Appel non autorisé | `X-API-Key` par tenant |
| API outbound hub | Envoi non autorisé | Clé tenant + consentement + fenêtre 24h |
| Consentement | Traitement sans accord | `enforce_consent` ; page `/wa/consent` signée par token |
| Session hijack | Faible (lié au `phone`) | Pas de données sensibles en session hub |
| Portal admin | Élévation | Auth Odoo + groupe SEDANA + `WA_HUB_ADMIN_API_KEY` |
| Pages `/wa/*` | Token guessing | Tokens consent/OTP à usage limité, `Cache-Control: no-store` |

## Secrets

| Secret | Stockage | Rotation |
|--------|----------|----------|
| `D360-API-KEY` | Hub `.env` + `ir.config_parameter` | 360dialog regenerate |
| `CLOUDFLARE_TUNNEL_TOKEN` | `.env` | Cloudflare dashboard |
| `WHATSAPP_CLOUD_VERIFY_TOKEN` | Config hub (ex. `rossignol-cloud`) | À la demande |
| `WA_HUB_ADMIN_API_KEY` | Hub `.env` | Manuel |
| `backend_api_key` (tenant) | Hub `tenant_api_key` → sync client | Par client |
| `ROSSIGNOL_BACKEND_API_KEY` | Rossignol `.env` | Sync depuis hub |

## Webhook Meta

- Répondre **200** rapidement (< 20 s)
- Ne pas exposer stack traces dans la réponse
- Valider `hub.verify_token` sur GET (gateway + Odoo)
- Gateway comme couche supplémentaire avant Odoo
- Optionnel phase 2 : signature `X-Hub-Signature-256`

## Consentement & conformité

| Mesure | Détail |
|--------|--------|
| Opt-in explicite | Case à cocher sur `/wa/consent` |
| Opt-out | `STOP` / `ARRET` → état `suspended` |
| Traçabilité | `sedana.whatsapp.consent` : `accepted_at`, `terms_version` |
| Blocage | Aucun forward si `state != accepted` |
| Migration | Numéros actifs pré-consentis (`migrate_consent_existing.xml`) |

## Communication inter-services

```
Hub ──HTTPS──► Client backend
     Headers: X-API-Key, X-Tenant-Code, X-Hub-Lang
     Timeout: 30s
     Retry: 0 (éviter double réponse WhatsApp)

Client ──HTTPS──► Hub outbound
     Headers: X-API-Key, X-Tenant-Code
     Garde-fous: consent + fenêtre 24h
```

## Données personnelles

| Donnée | Rétention suggérée |
|--------|-------------------|
| Numéro `phone` | Durée session + logs 90j |
| Consentement | Permanent (état + date acceptation) |
| Contenu messages | Logs 90j (support) |
| OTP | Hash seulement (existant) |
| Position GPS | Session métier uniquement (Rossignol) |

Conformité : politique de confidentialité SEDANA + accords clients (Rossignol, ZENA…).

## Hardening production

- Désactiver Baileys (`BAILEYS_ENABLED=false`) sur Rossignol
- Rossignol : `WHATSAPP_PROVIDER=wa_hub` (pas d'envoi direct Cloud)
- CORS restrictif sur APIs client
- Rate limiting Cloudflare sur `/api/v1/whatsapp/*`
- Monitoring alertes : échecs Cloud API > seuil
- Pas de numéro WABA pour tests manuels sortants
- `enforce_consent=true` en production