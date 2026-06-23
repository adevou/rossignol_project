# Architecture globale

## Vue d'ensemble

```mermaid
flowchart TB
    subgraph Client["Navigateur client"]
        Browser[Chrome / Safari / Mobile]
    end

    subgraph Production["Production (profil Docker)"]
        Nginx[Nginx :443]
    end

    subgraph Docker["Stack Docker Compose"]
        FE[Next.js Frontend :3000]
        API[Odoo LikOS :8069]
        PG[(PostgreSQL 15)]
        RD[(Redis 7)]
    end

    Browser --> Nginx
    Nginx --> FE
    Nginx --> API
    Browser --> FE
    FE -->|rewrite /api/v1| API
    API --> PG
    RD -.->|configuré, non utilisé| API
```

## Responsabilités par couche

| Couche | Technologie | Rôle |
|--------|-------------|------|
| **Présentation** | Next.js 14 (App Router) | Site client, proxy API, UI réservation |
| **API** | Odoo HTTP Controllers | REST JSON, JWT, CORS, validation métier |
| **Métier** | Odoo ORM (module custom) | Modèles, contraintes, workflows |
| **Persistance** | PostgreSQL | Données Odoo (salles, réservations, clients) |
| **Cache** | Redis | Prévu pour sessions JWT — **non branché** |
| **Reverse proxy** | Nginx | TLS, rate limiting, CORS prod (profil `production`) |
| **Documentation** | Vite + docs-apps | Portail specs (port 5173) |

## Communication inter-services

### Développement local

| Source | Destination | Mécanisme |
|--------|-------------|-----------|
| Navigateur → Frontend | `localhost:3000` | HTTP direct |
| Frontend → Odoo | `http://web:8069` | Rewrite Next.js (`ODOO_API_URL`) |
| Navigateur → Odoo | `localhost:4300` | Accès direct (back-office) |

### Production

| Domaine | Service |
|---------|---------|
| `rossignol-karaoke.com` | Frontend Next.js |
| `api.rossignol-karaoke.com` | Odoo API |

## Sous-modules Git

| Chemin | Dépôt distant |
|--------|---------------|
| `addons/rossignol_booking` | `git@github.com:adevou/rossignol_booking.git` |
| `frontend` | `git@github.com:adevou/rossignol-frontend.git` |
| `docs/components` | `git@github.com:FlowAfricaStudios/docs-apps-components.git` |

## Flux de données — création réservation

```mermaid
sequenceDiagram
    participant U as Client
    participant F as Next.js
    participant O as Odoo API
    participant DB as PostgreSQL

    U->>F: Soumet formulaire
    F->>O: POST /api/v1/reservations
    O->>O: Valider capacité & dates
    O->>DB: find_or_create client
    O->>DB: check_disponibilite()
    O->>DB: CREATE reservation (pending)
    O-->>F: 201 + référence
    F-->>U: Redirect /confirmation
    Note over O: TODO: notification email/SMS
```