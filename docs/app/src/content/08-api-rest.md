# API REST

Base URL : `/api/v1` - Format : JSON - Auth : Bearer JWT (routes admin/client)

## Format de réponse

### Succès

```json
{
  "success": true,
  "data": { ... },
  "message": "Optionnel"
}
```

### Erreur

```json
{
  "success": false,
  "error": {
    "message": "Description",
    "code": "ERR_400"
  }
}
```

## Endpoints publics

| Méthode | Route | Description |
|---------|-------|-------------|
| `GET` | `/health` | Santé de l'API |
| `GET` | `/` | Infos API & liste endpoints |
| `GET` | `/cors/status` | Debug CORS |
| `GET` | `/salles` | Liste salles actives |
| `GET` | `/salles/{id}` | Détail salle |
| `GET` | `/salles/{id}/disponibilites` | Horaires d'ouverture |
| `GET` | `/salles/{id}/creneaux?date_debut&date_fin` | Créneaux occupés |
| `POST` | `/salles/{id}/check-disponibilite` | Vérifier un créneau |
| `GET` | `/circonstances` | Liste circonstances |
| `POST` | `/reservations` | Créer réservation |
| `GET` | `/reservations/{reference}` | Détail par référence |
| `POST` | `/reservations/{reference}/cancel` | Annuler |

### Créer une réservation

```http
POST /api/v1/reservations
Content-Type: application/json

{
  "salle_id": 1,
  "client": {
    "prenoms": "Kofi",
    "nom": "Mensah",
    "email": "kofi@example.com",
    "telephone": "+22890123456"
  },
  "date_debut": "2026-06-25T15:00:00",
  "date_fin": "2026-06-25T17:00:00",
  "nb_personnes": 4,
  "circonstance_id": 1,
  "demande_particuliere": "Décoration anniversaire"
}
```

Réponse `201` : `{ "reservation": { "reference": "RES/...", "state": "pending", ... } }`

## Authentification

| Méthode | Route | Description |
|---------|-------|-------------|
| `POST` | `/auth/login` | Login admin Odoo → JWT |
| `POST` | `/auth/register` | Inscription client |
| `POST` | `/auth/client/login` | Login client (sans OTP) |
| `GET` | `/auth/me` | Profil connecté 🔒 |
| `POST` | `/auth/logout` | Révoquer token 🔒 |
| `POST` | `/auth/refresh` | Rafraîchir token 🔒 |

## Endpoints client 🔒 `token_type=client`

| Méthode | Route | Description |
|---------|-------|-------------|
| `GET` | `/client/profile` | Profil client |
| `PUT` | `/client/profile` | Modifier profil |
| `GET` | `/client/reservations` | Mes réservations |

## Endpoints admin 🔒 `token_type=admin`

| Méthode | Route | Description |
|---------|-------|-------------|
| `GET` | `/admin/dashboard` | Statistiques |
| `GET` | `/admin/reservations` | Liste (filtres, pagination) |
| `GET` | `/admin/reservations/{id}` | Détail |
| `POST` | `/admin/reservations/{id}/confirm` | Confirmer |
| `POST` | `/admin/reservations/{id}/cancel` | Annuler |
| `POST` | `/admin/reservations/{id}/done` | Terminer |
| `GET` | `/admin/clients` | Liste clients |
| `GET` | `/admin/clients/{id}` | Détail client |
| `PUT` | `/admin/clients/{id}` | Modifier client |
| `GET` | `/admin/clients/{id}/reservations` | Réservations client |
| `POST` | `/admin/salles` | Créer salle |
| `PUT` | `/admin/salles/{id}` | Modifier salle |
| `DELETE` | `/admin/salles/{id}` | Désactiver salle |
| `GET/POST` | `/admin/cors/config` | Config CORS |

## Codes HTTP

| Code | Signification |
|------|---------------|
| 200 | Succès |
| 201 | Créé |
| 400 | Validation échouée |
| 401 | Non authentifié |
| 403 | Accès refusé / CORS |
| 404 | Ressource introuvable |
| 409 | Créneau indisponible |
| 500 | Erreur interne |

## Proxy Next.js

Le frontend proxifie `/api/v1/*` vers Odoo via `next.config.js` :

```js
destination: `${process.env.ODOO_API_URL}/api/v1/:path*`
```

En Docker : `ODOO_API_URL=http://web:8069`