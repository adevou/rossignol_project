# Roadmap & backlog

## Avancement global

| Périmètre | Progression |
|-----------|-------------|
| Réservation client (MVP) | ~80 % |
| Back-office Odoo | ~85 % |
| API REST + JWT | ~90 % |
| Docker / DevOps | ~60 % |
| Intégrations (SMS, paiement) | ~0 % |
| Documentation | ~95 % (ce portail) |

## Phase A - MVP Production (priorité haute)

| # | Tâche | Effort |
|---|-------|--------|
| 1 | Notifications SEED Messages (SMS + email) | ✅ Fait |
| 2 | Sécuriser secrets & variables prod | 0.5j |
| 3 | Charger photos HD des salles | 0.5j |
| 4 | Aligner durée minimum → 2h | 0.5j |
| 5 | Créneaux dynamiques dans le frontend | 1j |
| 6 | Page annulation client | 1j |
| 7 | Corriger upstream Nginx pour Docker | 0.5j |

## Phase B - Exploitation

| # | Tâche | Effort |
|---|-------|--------|
| 8 | Intégration SEED Messages | ✅ Fait |
| 9 | Cron rappels J-1 + cleanup JWT | 0.5j |
| 10 | Notification admin (nouvelle résa) | 0.5j |
| 11 | Tests automatisés (API + E2E) | 2j |
| 12 | CI/CD GitHub Actions | 1j |
| 13 | Sauvegarde PostgreSQL automatisée | 0.5j |

## Phase C - Fonctionnalités avancées (v2)

| # | Tâche | Effort |
|---|-------|--------|
| 14 | Paiement TMoney / Flooz | 3j |
| 15 | Espace client (historique, profil) | 2j |
| 16 | Dashboard admin Next.js | 5j |
| 17 | Tarifs week-end & forfaits | 2j |
| 18 | Suggestion salle alternative | 1j |
| 19 | Export Excel/PDF | 1j |
| 20 | Google Calendar sync | 2j |
| 21 | Swagger/OpenAPI | 1j |
| 22 | Brancher Redis pour JWT | 1j |

## Écarts spec ↔ code

| Écart | Action |
|-------|--------|
| Durée min 1h vs 2h (spec) | Corriger contrainte ORM + frontend |
| Login client sans OTP | Implémenter OTP via SEED Messages SMS |
| `JWT_SECRET_KEY` env non utilisée | Brancher sur `jwt_token.py` |
| Redis inutilisé | Implémenter ou retirer du compose |
| `partner_id` jamais créé auto | Appeler `_create_partner()` dans `find_or_create` |
| Heures 15h-22h codées en dur | Utiliser `getSalleCreneaux` API |

## Planning initial (cahier des charges)

| Phase | Durée | Statut |
|-------|-------|--------|
| Analyse & conception | 2j | ✅ |
| Module Odoo | 4j | ✅ |
| Frontend Next.js | 4j | ✅ (~80 %) |
| Intégrations | 2j | ❌ |
| Tests | 1j | ❌ |
| Déploiement & formation | 1j | ⚠️ En cours |