# Contexte et objectifs

## Présentation du produit

**SEDANA WA Portal** est la plateforme centralisée de **SEDANA** pour exploiter **WhatsApp Business API** (Meta Cloud API via **360dialog**) au profit de **plusieurs clients** (établissements, marques, services).

Un **numéro WhatsApp Business SEDANA** (`+228 70 42 21 48`) sert de point d'entrée unique pour tous les parcours :

| Code client | Backend | Usage |
|-------------|---------|-------|
| `ROSSIGNOL` | `api-rossignol.sedana.cc` | Réservation salles karaoké (Lomé) |
| `ZENA` | Stack ZENA (`:9610`) | BusinessChat ZENA |
| `METEO` | Hub local (`plus_weather_wa`) | Prévisions météo Togo (PLUS) |

Le **hub SEDANA** (`sedana_whatsapp_hub`) reçoit tous les messages entrants via le **gateway 360dialog**, applique les garde-fous (consentement CGU, langue, fenêtre 24h), identifie le **client actif** via la session, et **route** la demande vers le serveur métier concerné.

## Problème adressé

| Avant | Après (WA Portal) |
|-------|-------------------|
| WhatsApp intégré dans chaque install (Rossignol, etc.) | WhatsApp = **produit SEDANA**, hub dédié `wa-hub-sedana` |
| Un numéro = un seul parcours | Un numéro = **N parcours** via menu SEDANA PLUS |
| Coûts 360dialog dispersés | Facturation et clé API **centralisées** chez SEDANA |
| Pas de visibilité multi-client | **Portal** : tenants, liens, consentements, fenêtres 24h, logs |

## Objectifs

1. **Hub unique** - webhook 360dialog → `wa-api.sedana.cc` (via gateway)
2. **Routage fédéré** - chaque client garde son backend (Odoo Rossignol, ZENA…)
3. **Consentement CGU** - page `/wa/consent` avant tout traitement
4. **Langue bilingue** - FR / EN sur chaque numéro
5. **SEDANA PLUS** - menu global, portal PWA `/wa/services`
6. **Session persistante** - une fois le client choisi, le parcours continue sans re-préfixer
7. **Portal admin** - gestion tenants, liens, clés API, consentements, fenêtres 24h
8. **Séparation produit** - `sedana_whatsapp_hub` chez SEDANA ; `sedana_baileys` (client) chez Rossignol

## Périmètre géographique & technique

| Information | Valeur |
|-------------|--------|
| **Éditeur** | SEDANA (sedana.tg) |
| **Domaine** | `sedana.cc` |
| **API hub (prod)** | `https://wa-api.sedana.cc` |
| **Portal public** | `https://wa-portal.sedana.cc` |
| **BSP** | 360dialog production `waba-v2.360dialog.io` |
| **Gateway** | `dialog360-gateway` (Node.js, port hôte `:4310`) |
| **Tunnel** | Cloudflare Tunnel nommé (token) |
| **Fuseau** | `Africa/Lome` |

## Principes directeurs

- **Le hub ne contient pas la logique métier** Rossignol (salles, créneaux, paiement) - il route.
- **Le client métier** expose un endpoint signé : `POST /api/v1/whatsapp/incoming`.
- **Consentement obligatoire** (`enforce_consent`) : aucun routage sans acceptation CGU.
- **Les messages texte** dans la fenêtre 24h sont **gratuits** (Meta) ; les **templates** sont facturés.
- **Baileys** (WhatsApp Web) est **hors périmètre produit** - réservé dev / comptes restreints Meta.

## Structure des dépôts

```
wa-hub-sedana/              # Stack hub SEDANA (Odoo + sedana_whatsapp_hub)
rossignol-booking/          # Stack Rossignol (Odoo + sedana_baileys + frontend)
docs/wa-portal/             # Cette documentation (port 5174)
```

## Contacts

| Canal | Coordonnée |
|-------|------------|
| Site | https://sedana.tg |
| Domaine technique | sedana.cc |
| Support WhatsApp pilote | +228 70 42 21 48 (SEDANA WABA) |