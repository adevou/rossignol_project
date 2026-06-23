# Roadmap et phases

## Phase 0 — Pilote (fait / en cours)

| Item | Statut |
|------|--------|
| Webhook 360dialog production | ✅ |
| Tunnel Cloudflare `sedana.cc` | ✅ |
| Bot Rossignol + Cloud API `/messages` | ✅ |
| Préfixe tenant `ROSSIGNOL` | ✅ |
| Relance identifiant manquant | ✅ |
| Modèle `sedana.whatsapp.tenant` | ✅ |
| Docs WA Portal | ✅ |

## Phase 1 — MVP Router (1–2 jours)

| Item | Effort |
|------|--------|
| Commande `GLOBAL MENU` | 30 min |
| Menu global SEDANA (liste tenants) | 1 h |
| Champs `backend_url` + `backend_api_key` | 1 h |
| Forward HTTP vers Rossignol | 2–4 h |
| Tests E2E téléphone externe | 1 h |
| Retirer config Cloud du compose Rossignol seul | 1 h |

## Phase 2 — Portal admin (1–2 semaines)

| Item | Effort |
|------|--------|
| Vues Odoo CRUD tenants | 1 j |
| Dashboard messages / erreurs | 2 j |
| Logs `whatsapp.message.log` | 1 j |
| Rôles `sedana_wa_admin` | 0.5 j |
| Déploiement `wa-portal.sedana.cc` | 0.5 j |

## Phase 3 — Multi-clients production

| Client | Backend | Priorité |
|--------|---------|----------|
| ROSSIGNOL | `api-rossignol.sedana.cc` | P0 |
| SEED | API SEED / webhook custom | P1 |
| SEDANA | Support interne | P2 |
| AYAEL | À spécifier | P3 |

## Phase 4 — Scale

| Item | Description |
|------|-------------|
| Multi-numéros WABA | Un numéro par gros client |
| Templates par tenant | Gestion portal |
| Facturation client SEDANA | Export conso par tenant |
| Déduplication webhooks | Redis `message_id` |
| Marketing Messages API | -7 % frais marketing |

## Estimation « router utilisable clients »

| Livrable | Délai réaliste |
|----------|----------------|
| Menu global + GLOBAL MENU + forward 1 client | **Demain** (4–6 h dev) |
| 3 clients routés | **+2–3 j** |
| Portal complet | **2 semaines** |

## Backlog technique

- [ ] Scinder `sedana_whatsapp_hub` / `sedana_whatsapp_client`
- [ ] Endpoint unifié `/api/v1/whatsapp/incoming`
- [ ] Instance Odoo hub dédiée SEDANA
- [ ] `wa-api.sedana.cc` distinct de Rossignol
- [ ] CI tests webhook payload fixtures
- [ ] Signature webhook Meta