# Stack technologique

## Backend — Odoo 16 (LikOS)

| Composant | Détail |
|-----------|--------|
| Image Docker | `liksoft/likos:v16-0-4` |
| Module | `rossignol_booking` v16.0.1.0.0 |
| ORM | Odoo natif |
| API | Controllers HTTP REST (`type='http'`) |
| Auth API | JWT custom HS256 (`rossignol.jwt.token`) |
| Validation | Contraintes ORM + validation controllers |
| Back-office | Vues Odoo XML (tree, form, calendar, pivot, graph) |

## Frontend — Next.js 14

| Composant | Version | Usage |
|-----------|---------|-------|
| Next.js | 14.1.0 | App Router, SSR/CSR |
| React | 18 | UI |
| Tailwind CSS | 3.3 | Styles |
| shadcn/ui | — | Composants (Button, Card, Calendar…) |
| TanStack Query | 5.x | Fetching & cache |
| React Hook Form | 7.x | Formulaires |
| Zod | 3.x | Validation schémas |
| date-fns | 3.x | Manipulation dates |
| lucide-react | — | Icônes |

### Pages

| Route | Fichier |
|-------|---------|
| `/` | `src/app/page.tsx` |
| `/reservation` | `src/app/reservation/page.tsx` |
| `/confirmation` | `src/app/confirmation/page.tsx` |
| `/contact` | `src/app/contact/page.tsx` |

## Base de données

| Service | Version | Rôle |
|---------|---------|------|
| PostgreSQL | 15 | Base Odoo |
| Redis | 7-alpine | Cache JWT (prévu) |

## Infrastructure

| Outil | Usage |
|-------|-------|
| Docker Compose | Orchestration multi-services |
| Nginx 1.25 | Reverse proxy production |
| Let's Encrypt | SSL (config préparée) |

## Documentation

| Outil | Usage |
|-------|-------|
| docs-apps-components | Package React réutilisable (sous-module) |
| Vite 7 | Build du portail docs |
| Mermaid | Diagrammes dans les pages Markdown |

## Contraintes techniques

- **Responsive** mobile-first
- **Temps de chargement** < 3 secondes
- **Navigateurs** Chrome, Firefox, Safari
- **Sauvegarde** quotidienne base Odoo (à configurer en prod)
- **CI/CD** GitHub Actions — **non configuré**