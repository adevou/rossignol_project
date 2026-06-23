# Règles de gestion

## RG-01 — Identification du tenant

| Règle | Description |
|-------|-------------|
| RG-01.1 | Le **code tenant** est en **MAJUSCULES** sans espace (`ROSSIGNOL`, `SEED`) |
| RG-01.2 | Format message : `{CODE} {RESTE}` — le premier mot est testé contre le registre tenants |
| RG-01.3 | Si le premier mot est un code valide, il est **consommé** ; le reste est la commande |
| RG-01.4 | Code seul (`ROSSIGNOL`) = équivalent à `{CODE} MENU` |

## RG-02 — Session utilisateur

| Règle | Description |
|-------|-------------|
| RG-02.1 | Une session est identifiée par **`wa_id`** (numéro WhatsApp normalisé, ex. `22892146591`) |
| RG-02.2 | Champ `tenant_code` mémorise le client actif |
| RG-02.3 | Tant que `tenant_code` est défini et que l'utilisateur n'envoie pas **GLOBAL MENU**, le préfixe est **optionnel** |
| RG-02.4 | TTL session métier : **30 minutes** d'inactivité (`last_activity`) — configurable |
| RG-02.5 | Changer de tenant en plein parcours : **annuler** le parcours en cours puis appliquer le nouveau code |

## RG-03 — GLOBAL MENU

| Règle | Description |
|-------|-------------|
| RG-03.1 | `GLOBAL MENU` (insensible à la casse) efface `tenant_code` et ramène au menu SEDANA |
| RG-03.2 | Ne pas confondre avec `MENU` seul (sans tenant → demande d'identifiant ou menu global selon implémentation) |
| RG-03.3 | Après GLOBAL MENU, l'utilisateur doit re-sélectionner un client |

## RG-04 — Message sans identifiant

| Règle | Description |
|-------|-------------|
| RG-04.1 | Si `tenant_code` vide et commande métier (`MENU`, `RESERVER`, …) → message **« Identifiant établissement requis »** |
| RG-04.2 | Le message liste les codes actifs : `• ROSSIGNOL MENU — Rossignol Karaoké` |
| RG-04.3 | `ANNULER` reste accepté même sans tenant (no-op ou message d'aide) |

## RG-05 — Routage backend

| Règle | Description |
|-------|-------------|
| RG-05.1 | Chaque tenant possède `backend_url` (base HTTPS) et `backend_api_key` |
| RG-05.2 | Le hub forward : `POST {backend_url}/api/v1/whatsapp/incoming` |
| RG-05.3 | Si `backend_url` vide → traitement **local** (mode pilote Rossignol sur même Odoo) |
| RG-05.4 | Timeout forward : **30 s** ; en échec → message utilisateur « Service temporairement indisponible » |

## RG-06 — Envoi sortant

| Règle | Description |
|-------|-------------|
| RG-06.1 | Production 360dialog : `POST https://waba-v2.360dialog.io/messages` (pas `/v1/messages`) |
| RG-06.2 | Sandbox : `POST https://waba-sandbox.360dialog.io/v1/messages` |
| RG-06.3 | On ne peut pas répondre au **numéro WABA lui-même** (ex. tests depuis +228 70422148 sur le même numéro) |
| RG-06.4 | Les réponses dans la **fenêtre 24h** après message utilisateur = messages **texte** gratuits |

## RG-07 — Séparation produit Rossignol

| Règle | Description |
|-------|-------------|
| RG-07.1 | L'install **Rossignol Booking** n'inclut **plus** la config 360dialog par défaut |
| RG-07.2 | Rossignol expose uniquement la logique bot + endpoint incoming signé |
| RG-07.3 | La clé `D360-API-KEY` reste **uniquement** sur le hub SEDANA |

## RG-08 — Numéros et tests

| Règle | Description |
|-------|-------------|
| RG-08.1 | Tests fonctionnels depuis un **téléphone différent** du numéro WABA |
| RG-08.2 | Exemple valide : `+228 92 14 65 91` → numéro Sedana `+228 70 42 21 48` |
| RG-08.3 | Sandbox 360dialog : numéro test lié via `START` au numéro sandbox brésilien |