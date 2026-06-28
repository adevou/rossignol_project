# Règles de gestion

## Politique de réservation

| Règle | Spécification | Implémentation actuelle |
|-------|---------------|------------------------|
| Durée minimum | **2 heures** (cahier des charges) | **1 heure** - à aligner |
| Délai de réservation | 24 h à l'avance minimum | ✅ Contrainte Odoo `_check_dates` |
| Annulation gratuite | Jusqu'à 48 h avant | ✅ API `/reservations/{ref}/cancel` |
| Annulation tardive | Acompte non remboursé (avertissement) | ✅ Warning dans la réponse API |

## Tarification

- **Tarif horaire** configuré par salle (`tarif_horaire` en FCFA)
- **Montant total** = durée (heures) × tarif horaire - calculé automatiquement
- Suppléments week-end / jours fériés : **non implémentés**
- Forfaits (3h, 5h, soirée) : **non implémentés**
- Options payantes (décoration, restauration) : **non implémentés**

## Gestion des conflits

### Vérification en temps réel

Lors de la création ou modification d'une réservation :

1. Vérification de la **capacité** (min/max personnes)
2. Vérification des **chevauchements horaires** sur la même salle
3. Exclusion des réservations `cancelled`
4. Vérification des **fermetures exceptionnelles**
5. Endpoint dédié : `POST /api/v1/salles/{id}/check-disponibilite`

### Domaine de conflit (ORM)

```python
domain = [
    ('salle_id', '=', salle_id),
    ('state', 'not in', ['cancelled']),
    '|',
    '&', ('date_debut', '<', date_fin), ('date_fin', '>', date_debut),
]
```

### Suggestion de salle alternative

Prévue dans le cahier des charges - **non implémentée** actuellement.

## Validation client

| Champ | Règle backend |
|-------|---------------|
| Email | Regex `^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$` |
| Téléphone | Format international `+?[0-9]{8,15}` |
| Client existant | Recherche par email **ou** téléphone (`find_or_create`) |

## Séquence de référence

Chaque réservation reçoit une référence unique via la séquence Odoo `rossignol.reservation` (ex. `RES/2026/0001`).