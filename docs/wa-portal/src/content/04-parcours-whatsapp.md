# Parcours WhatsApp

> **Ordre réel en production (v16.0.1.21+)** : Consentement CGU → Langue → SEDANA PLUS → Client → Bot métier.

## Vue d'ensemble

```mermaid
flowchart TD
    A[Message WhatsApp] --> B[Gateway + Hub webhook]
    B --> C{Consentement ?}
    C -->|Non| D[/wa/consent]
    C -->|Oui| E{Langue ?}
    E -->|Non| F[FR / EN]
    E -->|Oui| G{Commande}
    G -->|PLUS| H[Menu SEDANA PLUS]
    G -->|ROSSIGNOL / 1 / 2| I[Forward backend]
    I --> J[Bot client]
    J --> K[Réponses via Cloud API]
```

## Parcours 0 - Consentement CGU (nouveau)

```mermaid
sequenceDiagram
    participant U as Utilisateur
    participant H as Hub
    participant P as /wa/consent

    U->>H: premier message (ex. PLUS)
    H->>H: consent.state = pending
    H-->>U: CTA « Lire et accepter »
    U->>P: ouvre la page, coche CGU
    P->>H: POST /wa/consent/api/accept
    H-->>U: choix langue FR / EN
```

- Sans consentement **accepté** : aucun routage, pas de forward
- `STOP` → désabonnement (état **suspendu**)
- Voir [Exploitation PLUS](/doc/20-exploitation-plus)

## Parcours 1 - Choix de langue

```mermaid
sequenceDiagram
    participant U as Utilisateur
    participant H as Hub

    U->>H: message (si langue absente)
    H->>H: pending_inbound = message
    H-->>U: boutons Français / English
    U->>H: lang_fr ou LANG FR
    H->>H: set_lang + rejoue pending_inbound
```

Changement ultérieur : `LANG FR` / `LANG EN`.

## Parcours 2 - Menu SEDANA PLUS

Mots-clés : `PLUS`, `+`, `menu global`, `sedana menu`, `MENU` sans client actif.

```mermaid
sequenceDiagram
    participant U as Utilisateur
    participant H as Hub

    U->>H: PLUS
    H->>H: clear tenant, cancel session
    H-->>U: Accueil PLUS + CTA Liste des services
```

Liste des services : `https://wa-portal.sedana.cc/wa/services/list` (miroir menu numéroté).

## Parcours 3 - Sélection client

| Entrée utilisateur | Effet hub |
|--------------------|-----------|
| `ROSSIGNOL MENU` | tenant = ROSSIGNOL, forward `MENU` |
| `1` / `2` / `3` | N-ième client actif (ordre portal) |
| `ZENA MENU` | tenant = ZENA, forward `MENU` |
| `METEO MENU` | tenant = METEO (météo locale hub) |
| `MENU` (client déjà actif) | forward `MENU` sans préfixe |

```mermaid
sequenceDiagram
    participant U as Utilisateur
    participant H as Hub
    participant R as Backend client

    U->>H: ROSSIGNOL MENU
    H->>H: tenant_code = ROSSIGNOL
    H->>R: POST /api/v1/whatsapp/incoming
    R-->>H: messages[]
    H-->>U: Menu Rossignol
```

## Parcours 4 - Réservation sans re-préfixer

```mermaid
sequenceDiagram
    participant U as Utilisateur
    participant H as Hub
    participant R as Rossignol

    Note over U,H: tenant_code = ROSSIGNOL en session
    U->>H: 1 (choix salle)
    H->>R: forward
    R-->>H: étapes choose_date…
    H-->>U: messages guidés
```

## Parcours 5 - Retour menu global

| Commande | Effet |
|----------|-------|
| `PLUS` / `+` | Reset tenant → menu SEDANA PLUS |
| `GLOBAL MENU` | Legacy - même effet que PLUS |

## Parcours 6 - OTP réservation (Rossignol)

| Étape | Message | Système |
|-------|---------|---------|
| 1 | `ROSSIGNOL RESERVER` | OTP (WhatsApp ou SMS) |
| 2 | `CODE 847291` ou page `/wa/otp` | Validation → choix salle |
| 3 | `1` | Choix date / créneau |
| … | … | Récap + lien `/wa/payment` |

## Parcours 7 - Localisation (option 4 Rossignol)

1. Utilisateur partage sa position GPS
2. Hub forward `location` vers Rossignol
3. Bot renvoie itinéraire (texte + CTA Maps, sans double carte)

## Matrice commandes × état

| Commande | Pas de consent | Pas de langue | Pas de tenant | Tenant actif |
|----------|----------------|---------------|---------------|--------------|
| (tout) | CGU requis | Choix langue | - | - |
| `PLUS` | - | - | Menu PLUS | Reset → PLUS |
| `MENU` | - | - | Menu PLUS ou liste | Forward MENU |
| `ROSSIGNOL …` | - | - | Sélection + forward | Forward |
| `STOP` | Suspend | Suspend | Suspend | Suspend |
| `RESERVER` | - | - | Liste clients | Forward |

## Erreurs utilisateur courantes

| Symptôme | Cause | Solution |
|----------|-------|----------|
| Pas de réponse | Test depuis numéro WABA | Autre téléphone |
| Lien CGU seulement | Consentement pending | Accepter sur `/wa/consent` |
| « Fenêtre 24h fermée » | Garde-fou fenêtre | Corrigé v16.0.1.20+ ; voir exploitation |
| « Identifiant requis » | Pas de tenant | `ROSSIGNOL MENU` ou `1` |
| HTTP 400 mark_read | wamid test invalide | Normal en test curl |