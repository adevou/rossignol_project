# Module Odoo `rossignol_booking`

## Informations module

| Propriété | Valeur |
|-----------|--------|
| Nom technique | `rossignol_booking` |
| Version | 16.0.1.0.0 |
| Dépendances | `base` |
| Application | Oui |
| Auteur | SEDANA |

## Structure du module

```
addons/rossignol_booking/
├── __manifest__.py
├── models/
│   ├── salle.py              # Salles + images
│   ├── equipement.py         # Équipements
│   ├── equipement_type.py    # Types
│   ├── reservation.py        # Réservations + contraintes
│   ├── client.py             # Clients
│   ├── circonstance.py       # Occasions
│   ├── disponibilite.py      # Horaires + fermetures
│   └── jwt_token.py          # JWT
├── controllers/
│   ├── main.py               # CORS, health, helpers
│   ├── auth.py               # Authentification
│   ├── salle.py              # Salles & disponibilités
│   ├── reservation.py        # Réservations & dashboard
│   └── client.py             # Profil & admin clients
├── views/                    # Vues back-office XML
├── security/
│   ├── security.xml          # Groupes
│   └── ir.model.access.csv   # ACL
└── data/                     # Données initiales
```

## Installation

1. Démarrer Odoo : `docker compose up web -d`
2. Accéder à http://localhost:4300
3. Créer/sélectionner une base de données
4. **Apps** → rechercher « Rossignol Booking » → Installer
5. Vérifier : `curl http://localhost:4300/api/v1/health`

## Back-office - menus

| Menu | Modèle | Vues |
|------|--------|------|
| Réservations | `rossignol.reservation` | tree, calendar, form, pivot, graph |
| Réservations du jour | Filtre today | tree, calendar |
| Salles | `rossignol.salle` | tree, form |
| Clients | `rossignol.client` | tree, form |
| Circonstances | `rossignol.circonstance` | tree, form |
| Disponibilités | `rossignol.disponibilite` | tree, form |
| Fermetures | `rossignol.fermeture` | tree, form |

## Actions workflow

| Méthode | Transition | Effet |
|---------|------------|-------|
| `action_confirm()` | draft/pending → confirmed | `date_confirmation` = now |
| `action_cancel()` | * → cancelled | `date_annulation` = now |
| `action_done()` | confirmed → done | - |
| `action_reset_draft()` | * → draft | - |

> Les notifications client (SMS + email) sont envoyées via **SEED Messages** (`rossignol.seed.messages`). Configuration : menu **SEED Messages (SMS & Email)**.

## Configuration Odoo (`config/odoo.conf`)

| Paramètre | Valeur |
|-----------|--------|
| `addons_path` | `/mnt/extra-addons` |
| `db_host` | `db` |
| `xmlrpc_port` | 8069 |
| `workers` | 2 |
| `cors_allowed_origins` | Domaines production |