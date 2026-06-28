# Roadmap et phases

## Phase 0 - Pilote monorepo (fait)

| Item | Statut |
|------|--------|
| Webhook 360dialog production | ✅ |
| Tunnel Cloudflare `sedana.cc` | ✅ |
| Bot Rossignol + Cloud API | ✅ |
| Préfixe tenant `ROSSIGNOL` | ✅ |
| Modèle `sedana.whatsapp.tenant` | ✅ |
| Docs WA Portal | ✅ |

## Phase 1 - MVP Router (fait)

| Item | Statut |
|------|--------|
| Menu SEDANA PLUS | ✅ |
| Champs `backend_url` + clés API tenant | ✅ |
| Forward HTTP vers Rossignol | ✅ |
| Tests E2E téléphone externe | ✅ |
| Endpoint `/api/v1/whatsapp/incoming` | ✅ |
| Stack `wa-hub-sedana` déployée | ✅ |
| Webhook → `wa-api.sedana.cc` | ✅ |
| Gateway `dialog360-gateway` | ✅ |

## Phase 2 - Portal & garde-fous (fait / en cours)

| Item | Statut |
|------|--------|
| Vues Odoo CRUD tenants + liens | ✅ |
| Logs `whatsapp.message.log` | ✅ |
| Consentement CGU (`/wa/consent`) | ✅ v16.0.1.21 |
| Choix langue FR / EN | ✅ |
| Fenêtre service 24h + API | ✅ |
| Portal PWA `/wa/services` | ✅ |
| Pages OTP / paiement hub | ✅ |
| API admin (`tenants`, `sessions`, `health`) | ✅ |
| API outbound backend | ✅ |
| Tenant METEO (`plus_weather_wa`) | ✅ |
| Tenant ZENA | ✅ |
| Dashboard messages / erreurs avancé | ⏳ |
| Rôles `sedana_wa_support` | ⏳ |
| Gestion templates WABA portal | ⏳ |

## Phase 3 - Multi-clients production (en cours)

| Client | Backend | Statut |
|--------|---------|--------|
| ROSSIGNOL | `api-rossignol.sedana.cc` | ✅ Production |
| ZENA | Stack ZENA `:9610` | ✅ Production |
| METEO | Hub local | ✅ Production |
| SEED | API SEED / webhook custom | ⏳ |
| CNSS / INAM | Stacks dédiées | 📋 Spécifié |

## Phase 4 - Scale (à venir)

| Item | Description |
|------|-------------|
| Multi-numéros WABA | Un numéro par gros client |
| Templates par tenant | Gestion portal |
| Facturation client SEDANA | Export conso par tenant |
| Déduplication webhooks | Redis `message_id` |
| Marketing Messages API | -7 % frais marketing |
| Scission `rossignol_whatsapp` | Extraction bot depuis `sedana_baileys` |
| Signature webhook Meta | `X-Hub-Signature-256` |

## Correctifs récents (juin 2026)

| Version | Correctif |
|---------|-----------|
| v16.0.1.21 | Consentement CGU + fix fenêtre 24h webhook (`skip_window_check`) |
| v16.0.1.20 | Fenêtre 24h modèle + garde-fou outbound |
| v16.0.4.18 (Rossignol) | Client fédéré, location, i18n, hub outbound |

## Backlog technique

- [x] **Design fédéré** - voir [Hub fédéré & clients](/doc/19-architecture-federée-hub-client)
- [x] Module `sedana_whatsapp_hub` (stack dédiée)
- [x] Modèle `tenant_link` (URLs dynamiques)
- [x] Endpoint unifié `/api/v1/whatsapp/incoming`
- [x] Instance Odoo hub dédiée SEDANA
- [x] `wa-api.sedana.cc` distinct de Rossignol
- [x] Consentement + langue avant routage
- [ ] Scinder `sedana_whatsapp_client` / `rossignol_whatsapp`
- [ ] CI tests webhook payload fixtures
- [ ] Signature webhook Meta
- [ ] Dashboard conso templates automatisé