# Contexte et objectifs

## Présentation du projet

**Rossignol Karaoke** est un établissement de karaoké privatif situé à Kégué, Lomé (Togo). Il propose trois salles distinctes, un service de bar et de restauration.

Ce projet — **Rossignol Booking** — met en place un **système de réservation en ligne** permettant aux clients de réserver une salle 24h/24, et aux administrateurs de centraliser la gestion des créneaux.

| Information | Valeur |
|-------------|--------|
| **Client** | Rossignol Karaoke |
| **Éditeur technique** | SEDANA (sedana.tg) |
| **Localisation** | Lomé, Togo (fuseau `Africa/Lome`) |
| **Version** | 1.0.0 |
| **Licence module Odoo** | LGPL-3 |

## Objectifs métier

1. **Permettre la réservation en ligne** — formulaire accessible depuis le site web, sans appel téléphonique
2. **Réduire la charge du personnel** — moins d'appels pour vérifier les disponibilités
3. **Améliorer l'expérience client** — parcours fluide, mobile-first (70 % des utilisateurs sur smartphone)
4. **Centraliser les réservations** — un seul back-office pour toutes les salles
5. **Optimiser le taux d'occupation** — visibilité en temps réel des créneaux libres

## Critères de succès

| Indicateur | Cible |
|------------|-------|
| Taux d'adoption en ligne | 50 % des réservations sous 3 mois |
| Satisfaction client | Note moyenne > 4/5 |
| Réduction des appels | −40 % |
| Double réservation | Zéro tolérance |
| Autonomie admin | Configuration des salles sans développeur |

## Structure du dépôt

Le projet est un **monorepo** avec sous-modules Git :

```
rossignol-booking/
├── addons/rossignol_booking/   # Module Odoo 16 (sous-module)
├── frontend/                   # Application Next.js 14 (sous-module)
├── docs/
│   ├── components/             # Package docs-apps (sous-module)
│   └── app/                    # Portail de documentation (ce site)
├── config/                     # Odoo, Nginx, variables d'environnement
└── docker-compose.yml          # Orchestration locale & production
```

## Contacts

| Canal | Coordonnée |
|-------|------------|
| Téléphone | +228 70 80 07 07 |
| Email | lerossignolkaraoke@gmail.com |
| Instagram | @LeRossignolKaraoke |
| Adresse | Kégué, à 200 m de l'Hôtel O'Balkan, Lomé |