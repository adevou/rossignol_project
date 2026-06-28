# Périmètre fonctionnel

## Salles configurées

| Salle | Capacité | Tarif/heure | Équipements |
|-------|----------|-------------|-------------|
| **Salle De Bain** | 1 - 6 pers. | 15 000 FCFA | 2 micros, 1 TV, 1 tablette, 1 clim |
| **Salle Piste** | 7 - 12 pers. | 25 000 FCFA | 2 micros, 1 TV, 1 tablette, 1 clim |
| **Salle Disco** | 11 - 30 pers. | 40 000 FCFA | 2 micros, 2 TV, 1 tablette, 2 clim |

## Module de configuration (back-office Odoo)

### Paramètres par salle

- Nom, statut actif/inactif
- Capacité min/max, tarif horaire
- Photos (image principale + galerie)
- Description HTML personnalisée
- Équipements liés (type + quantité)

### Gestion des disponibilités

- Horaires d'ouverture par jour de la semaine (`rossignol.disponibilite`)
- Blocage de créneaux spécifiques
- Fermetures exceptionnelles (`rossignol.fermeture`) - par salle ou générales

### Circonstances de réservation

Types pré-configurés : Anniversaire, Afterwork, Team Building, Date, EVJF, EVJG.

## Formulaire de réservation (côté client)

### Informations client

| Champ | Obligatoire | Validation |
|-------|-------------|------------|
| Prénoms | Oui | Min. 2 caractères |
| Nom | Non | - |
| Email | Oui | Format email valide |
| Téléphone | Oui | Format +228 (Togo) |

### Détails de réservation

- Choix de salle (avec équipements et tarif affichés)
- Nombre de personnes (borné par capacité salle)
- Date (calendrier, min. J+1)
- Heure de début et durée
- Circonstance (optionnel)
- Demande particulière (texte libre, optionnel)

## Back-office administratif

| Fonctionnalité | Implémentation | Statut |
|----------------|----------------|--------|
| Tableau de bord réservations | Vues Odoo (liste, calendrier, pivot, graph) + API `/admin/dashboard` | ✅ |
| Gestion des salles | Vues Odoo + API admin salles | ✅ |
| Confirmation / annulation | Actions Odoo + API admin | ✅ |
| Historique client | Modèle `rossignol.client` + vues | ✅ |
| Statistiques d'occupation | Pivot & graph Odoo | ✅ |
| Export Excel/PDF | - | ❌ À faire |
| Notifications email/SMS | SEED Messages (`rossignol.seed.messages`) | ✅ |

## États d'une réservation

```mermaid
stateDiagram-v2
    [*] --> draft: Création manuelle
    [*] --> pending: Réservation en ligne
    pending --> confirmed: Admin confirme
    draft --> confirmed: Admin confirme
    confirmed --> done: Séance terminée
    pending --> cancelled: Annulation
    confirmed --> cancelled: Annulation
    draft --> cancelled: Annulation
    done --> [*]
    cancelled --> [*]
```