# Portal admin SEDANA

## Objectif

Interface web (Odoo backend ou app dédiée) pour **SEDANA Ops** — gestion multi-client WhatsApp sans accès shell.

## Écrans v1.1

### Dashboard

| Widget | Contenu |
|--------|---------|
| Messages 24h | Inbound / outbound par tenant |
| Sessions actives | Nombre, répartition tenant |
| Erreurs | Derniers `failed` Meta |
| Solde 360dialog | Lien vers Hub 360dialog |

### Tenants (CRUD)

| Champ formulaire | Validation |
|------------------|------------|
| Code | `[A-Z0-9_]{2,32}` unique |
| Nom | Requis |
| Backend URL | HTTPS valide |
| Backend API Key | Générer / coller |
| Booking / Payment URL | Optionnel |
| Actif | Checkbox |
| Séquence menu | Entier |

Actions :

- Tester connectivité backend (`GET /health`)
- Envoyer message test (admin only)

### Webhook & API Cloud

| Action | Description |
|--------|-------------|
| Afficher URL webhook | Copier vers presse-papier |
| Enregistrer webhook | Appel 360dialog |
| Vérifier tunnel | Ping `health` public |

### Sessions (support)

| Colonne | Description |
|---------|-------------|
| Téléphone | Masqué partiellement |
| Tenant | Code actif |
| État | idle / choose_salle / … |
| Dernière activité | Timestamp |
| Action | Forcer GLOBAL MENU / reset |

### Templates (phase 2)

- Liste templates par WABA
- Statut approbation Meta
- Lien création 360dialog

## Rôles

| Rôle | Permissions |
|------|-------------|
| `sedana_wa_admin` | CRUD tenants, webhook, logs |
| `sedana_wa_support` | Lecture sessions + logs |
| `client_viewer` | Stats son tenant uniquement (phase 3) |

## URL cible

```
https://wa-portal.sedana.cc
```

Phase pilote : menus Odoo **SEDANA WhatsApp Pro** + `sedana.whatsapp.tenant`.

## Notifications admin

| Événement | Canal |
|-----------|-------|
| Backend down | Email SEDANA |
| Solde 360dialog bas | Email (auto-recharge) |
| Pic erreurs 400/502 | Slack / email (phase 2) |