# Contexte et objectifs

## Présentation du produit

**SEDANA WA Portal** est la plateforme centralisée de **SEDANA** pour exploiter **WhatsApp Business API** (Meta Cloud API via **360dialog**) au profit de **plusieurs clients** (établissements, marques, services).

Un **même numéro WhatsApp Business** (ou un pool de numéros gérés par SEDANA) peut servir :

| Code client | Exemple d'usage |
|-------------|-----------------|
| `ROSSIGNOL` | Réservation salles karaoké (Lomé) |
| `SEED` | Notifications / services SEED |
| `SEDANA` | Support interne SEDANA |
| `AYAEL` | Autre client métier |

Le **hub SEDANA** reçoit tous les messages entrants, identifie le **client actif** via la session, et **route** la demande vers le serveur métier du client concerné.

## Problème adressé

| Avant | Après (WA Portal) |
|-------|-------------------|
| WhatsApp intégré dans chaque install (Rossignol, etc.) | WhatsApp = **produit SEDANA**, pas livré par défaut dans Rossignol |
| Un numéro = un seul parcours | Un numéro = **N parcours** via code client |
| Coûts 360dialog dispersés | Facturation et clés API **centralisées** chez SEDANA |
| Pas de visibilité multi-client | **Portal** : tenants, routes, logs, templates |

## Objectifs

1. **Hub unique** — webhook 360dialog → `api.sedana.cc` (ou sous-domaine dédié)
2. **Routage fédéré** — chaque client garde son backend (Odoo Rossignol, API SEED, etc.)
3. **Session persistante** — une fois le client choisi (`ROSSIGNOL`), le parcours continue sans re-préfixer
4. **GLOBAL MENU** — commande pour revenir au menu SEDANA et changer de client
5. **Portal admin** — gestion des tenants, URLs backend, clés, webhooks, statistiques
6. **Séparation produit** — module `sedana_whatsapp_hub` chez SEDANA ; module léger `sedana_whatsapp_client` chez chaque client

## Périmètre géographique & technique

| Information | Valeur |
|-------------|--------|
| **Éditeur** | SEDANA (sedana.tg) |
| **Domaine** | `sedana.cc` |
| **API hub (prod)** | `https://api-rossignol.sedana.cc` (phase pilote) → `https://wa-api.sedana.cc` (cible) |
| **BSP** | 360dialog (sandbox + production `waba-v2.360dialog.io`) |
| **Tunnel** | Cloudflare Tunnel nommé (token) |
| **Fuseau** | `Africa/Accra` / `Africa/Lome` selon WABA |

## Principes directeurs

- **Le hub ne contient pas la logique métier** Rossignol (salles, créneaux, paiement) — il route.
- **Le client métier** expose un endpoint signé : `POST /api/v1/whatsapp/incoming`.
- **Les messages texte** dans la fenêtre 24h sont **gratuits** (Meta) ; les **templates** sont facturés selon catégorie (voir chapitre Facturation).
- **Baileys** (WhatsApp Web) est **hors périmètre produit** WA Portal — réservé dev / comptes restreints Meta.

## Structure du dépôt (documentation)

```
docs/
├── components/          # Package docs-apps (partagé)
├── app/                 # Docs Rossignol Booking
└── wa-portal/           # Docs SEDANA WA Portal (ce site, port 5174)
```

## Contacts

| Canal | Coordonnée |
|-------|------------|
| Site | https://sedana.tg |
| Domaine technique | sedana.cc |
| Support WhatsApp pilote | +228 70 42 21 48 (SEDANA WABA) |