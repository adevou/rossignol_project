# Modèle de données

## Diagramme entité-relation

```mermaid
erDiagram
    SALLE ||--o{ EQUIPEMENT : contient
    SALLE ||--o{ DISPONIBILITE : horaires
    SALLE ||--o{ RESERVATION : accueille
    SALLE ||--o{ SALLE_IMAGE : photos
    CLIENT ||--o{ RESERVATION : effectue
    CIRCONSTANCE ||--o{ RESERVATION : type
    EQUIPEMENT }o--|| EQUIPEMENT_TYPE : type
    FERMETURE }o--o| SALLE : bloque
    JWT_TOKEN }o--o| CLIENT : client
    JWT_TOKEN }o--o| RES_USERS : admin
    CLIENT }o--o| RES_PARTNER : contact

    SALLE {
        string name
        int capacite_min
        int capacite_max
        float tarif_horaire
        bool active
    }
    RESERVATION {
        string reference
        datetime date_debut
        datetime date_fin
        int nb_personnes
        string state
        float montant_total
    }
    CLIENT {
        string prenoms
        string nom
        string email
        string telephone
    }
```

## Modèles Odoo

### `rossignol.salle`

| Champ | Type | Description |
|-------|------|-------------|
| `name` | Char | Nom de la salle |
| `active` | Boolean | Active/inactive |
| `capacite_min` / `capacite_max` | Integer | Bornes de capacité |
| `tarif_horaire` | Float | Tarif FCFA/heure |
| `description` | Html | Description riche |
| `image_principale` | Binary | Photo principale |
| `equipement_ids` | One2many | Équipements |
| `disponibilite_ids` | One2many | Horaires par jour |
| `reservation_ids` | One2many | Réservations |

### `rossignol.reservation`

| Champ | Type | Description |
|-------|------|-------------|
| `reference` | Char | Séquence auto |
| `salle_id` | Many2one | Salle réservée |
| `client_id` | Many2one | Client |
| `circonstance_id` | Many2one | Occasion (optionnel) |
| `date_debut` / `date_fin` | Datetime | Créneau |
| `nb_personnes` | Integer | Effectif |
| `demande_particuliere` | Text | Notes client |
| `state` | Selection | draft, pending, confirmed, done, cancelled |
| `duree` | Float (computed) | Durée en heures |
| `montant_total` | Float (computed) | Prix total FCFA |

### `rossignol.client`

| Champ | Type | Description |
|-------|------|-------------|
| `prenoms` | Char | Obligatoire |
| `nom` | Char | Optionnel |
| `email` | Char | Obligatoire, unique par recherche |
| `telephone` | Char | Obligatoire, format +228 |
| `partner_id` | Many2one | Lien `res.partner` (création manuelle) |

### Autres modèles

| Modèle | Rôle |
|--------|------|
| `rossignol.equipement` | Quantité d'équipement par salle |
| `rossignol.equipement.type` | Types (micro, TV, tablette, clim…) |
| `rossignol.circonstance` | Occasions de réservation |
| `rossignol.disponibilite` | Horaires ouverture par jour (0=lundi…6=dimanche) |
| `rossignol.fermeture` | Fermetures exceptionnelles |
| `rossignol.salle.image` | Galerie photos |
| `rossignol.jwt.token` | Tokens JWT persistés |

## Données initiales (seed)

Fichiers XML dans `addons/rossignol_booking/data/` :

- `salle_data.xml` - 3 salles + équipements + horaires
- `equipement_type_data.xml` - types d'équipements
- `circonstance_data.xml` - 6 circonstances

## Groupes de sécurité

| Groupe | Permissions |
|--------|-------------|
| `group_rossignol_user` | Lecture |
| `group_rossignol_manager` | CRUD complet |