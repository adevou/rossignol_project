# Parcours utilisateur

## Parcours client (site web)

```mermaid
flowchart TD
    A[Accueil /] --> B[Choix salle]
    B --> C[Saisie infos personnelles]
    C --> D[Sélection date & heure]
    D --> E{Vérification disponibilité}
    E -->|Disponible| F[Récapitulatif & validation]
    E -->|Indisponible| D
    F --> G[Création réservation API]
    G --> H[Page confirmation]
    H --> I[Email/SMS confirmation]
    I -.->|À implémenter| I
```

### Étapes détaillées

| # | Étape | Route | Composant |
|---|-------|-------|-----------|
| 1 | Découverte des salles | `/` | `SalleCard`, hero |
| 2 | Formulaire multi-étapes | `/reservation` | `SalleSelector`, `TimeSelector`, `PersonSelector` |
| 3 | Confirmation | `/confirmation?ref=...` | Récapitulatif avec référence |
| 4 | Contact | `/contact` | Coordonnées établissement |

### Pages non implémentées (v2)

- Espace client (historique réservations)
- Annulation en ligne par référence
- Authentification client (OTP SMS/email)

## Parcours administrateur

```mermaid
flowchart TD
    A[Notification nouvelle résa] -.->|À implémenter| B[Back-office Odoo]
    B --> C{Décision}
    C -->|Valider| D[action_confirm → confirmed]
    C -->|Annuler| E[action_cancel → cancelled]
    D --> F[Notification client]
    E --> F
    F -.->|À implémenter| F
    D --> G[Séance terminée → done]
```

### Accès back-office

1. Ouvrir http://localhost:4300/web (ou domaine production)
2. Se connecter avec un utilisateur Odoo admin
3. Menu **Rossignol Booking** :
   - Réservations (liste, calendrier, pivot)
   - Réservations du jour
   - Salles, Clients, Circonstances
   - Disponibilités & fermetures

### API admin (alternative au back-office Odoo)

Un dashboard SPA Next.js est prévu mais **non développé**. L'API est prête :

- `GET /api/v1/admin/dashboard` — statistiques
- `GET /api/v1/admin/reservations` — liste paginée
- `POST /api/v1/admin/reservations/{id}/confirm` — confirmer
- `POST /api/v1/admin/reservations/{id}/cancel` — annuler

## Charte graphique (frontend)

| Élément | Valeur |
|---------|--------|
| Couleur principale | `#1a1a4e` (bleu nuit) |
| Couleur secondaire | `#2E7D32` (vert) |
| Accent | `#4CAF50` (vert clair) |
| Typographie | Tailwind + shadcn/ui |
| Ambiance | Festive, chaleureuse, mobile-first |