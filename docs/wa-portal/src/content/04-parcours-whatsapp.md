# Parcours WhatsApp

## Parcours 1 — Première interaction (menu global)

```mermaid
sequenceDiagram
    participant U as Utilisateur
    participant W as WABA SEDANA
    participant H as Hub SEDANA

    U->>W: MENU
    W->>H: webhook message
    H->>H: session sans tenant
    H-->>U: Identifiant requis + liste clients
```

**Message type :**

```
Identifiant établissement requis

Ce numéro WhatsApp dessert plusieurs clients.
Préfixez chaque commande avec le code établissement :

• ROSSIGNOL MENU — Rossignol Karaoké
• SEED MENU — SEED Messages
...

Exemple : ROSSIGNOL RESERVER
```

## Parcours 2 — Sélection client Rossignol

```mermaid
sequenceDiagram
    participant U as Utilisateur
    participant H as Hub SEDANA
    participant R as Backend Rossignol

    U->>H: ROSSIGNOL MENU
    H->>H: tenant_code = ROSSIGNOL
    alt Mode fédéré
        H->>R: POST /api/v1/whatsapp/incoming
        R-->>H: messages[]
    else Mode local (pilote)
        H->>H: bot Rossignol interne
    end
    H-->>U: Menu Rossignol Karaoké
```

## Parcours 3 — Réservation sans re-préfixer

```mermaid
sequenceDiagram
    participant U as Utilisateur
    participant H as Hub
    participant R as Rossignol

    Note over U,H: tenant_code = ROSSIGNOL déjà en session
    U->>H: RESERVER
    H->>R: forward (phone, text, tenant, session_id)
    R-->>H: étapes choix salle / date...
    H-->>U: messages guidés
```

## Parcours 4 — Changement de client (GLOBAL MENU)

```mermaid
sequenceDiagram
    participant U as Utilisateur
    participant H as Hub

    U->>H: GLOBAL MENU
    H->>H: cancel parcours + tenant_code = null
    H-->>U: Menu global SEDANA
    U->>H: SEED MENU
    H->>H: tenant_code = SEED
    H-->>U: Menu SEED
```

## Parcours 5 — OTP réservation (Rossignol)

| Étape | Message utilisateur | Réponse système |
|-------|---------------------|-----------------|
| 1 | `ROSSIGNOL RESERVER` | Code OTP envoyé (WhatsApp ou SMS SEED) |
| 2 | `CODE 847291` | Code validé → choix salle |
| 3 | `1` | Choix date |
| 4 | `15/07` | Choix horaire |
| … | … | Récap + lien paiement |

## Matrice commandes × état session

| Commande | Pas de tenant | Tenant Rossignol idle | Tenant Rossignol en réservation |
|----------|---------------|----------------------|--------------------------------|
| `MENU` | Demande identifiant | Menu Rossignol | Aide contextuelle |
| `GLOBAL MENU` | Menu global | Menu global | Annule + menu global |
| `ROSSIGNOL MENU` | Menu Rossignol | Menu Rossignol | Menu Rossignol |
| `RESERVER` | Demande identifiant | Démarre réservation | Interprété selon étape |
| `ANNULER` | Message aide | Annule réservation | Annule réservation |

## Erreurs utilisateur courantes

| Symptôme | Cause | Solution |
|----------|-------|----------|
| Pas de réponse | Test depuis le numéro WABA | Utiliser un autre téléphone |
| Pas de réponse | Webhook Cloudflare / tunnel down | Vérifier `api-*.sedana.cc/health` |
| HTTP 400 envoi | Mauvais endpoint (`/v1/messages` en prod) | Utiliser `/messages` sur waba-v2 |
| « Identifiant requis » | Pas de préfixe première fois | `ROSSIGNOL MENU` |