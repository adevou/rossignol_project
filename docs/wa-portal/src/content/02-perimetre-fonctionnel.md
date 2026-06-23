# Périmètre fonctionnel

## In scope (v1)

### Hub SEDANA

| ID | Fonctionnalité | Priorité |
|----|----------------|----------|
| H-01 | Réception webhook 360dialog (GET verify + POST messages) | P0 |
| H-02 | Registre des **tenants** (code, nom, URL backend, clé) | P0 |
| H-03 | **Session** par numéro utilisateur (`wa_id`) + `tenant_code` | P0 |
| H-04 | Menu global SEDANA (liste des clients actifs) | P0 |
| H-05 | Préfixe commande `{CODE} {COMMANDE}` (ex. `ROSSIGNOL MENU`) | P0 |
| H-06 | Commande **GLOBAL MENU** — reset session, menu global | P0 |
| H-07 | Relance si identifiant absent (« établissement requis ») | P0 |
| H-08 | Forward HTTP vers backend client avec payload normalisé | P1 |
| H-09 | Envoi réponses via API Cloud (`POST /messages`) | P0 |
| H-10 | Logs entrants / sortants / erreurs par tenant | P1 |

### Portal admin (v1.1)

| ID | Fonctionnalité | Priorité |
|----|----------------|----------|
| P-01 | CRUD tenants (code, nom, URLs, actif) | P1 |
| P-02 | Configuration webhook 360dialog (URL hub) | P0 |
| P-03 | Vue sessions actives par téléphone | P2 |
| P-04 | Gestion templates WABA par tenant | P2 |
| P-05 | Tableau de bord messages (24h / mois) | P2 |

### Client métier (ex. Rossignol)

| ID | Fonctionnalité | Priorité |
|----|----------------|----------|
| C-01 | Endpoint `POST /api/v1/whatsapp/incoming` | P0 |
| C-02 | Bot réservation guidé (salles, OTP, paiement) | P0 |
| C-03 | Réponses structurées JSON → hub ou envoi direct | P1 |
| C-04 | **Non inclusion** config 360dialog dans install Rossignol | P0 |

## Out of scope (v1)

| Exclusion | Raison |
|-----------|--------|
| Baileys en production | Compte Meta restreint (erreur 463) ; non supporté BSP |
| Multi-numéro WABA automatisé | Phase ultérieure |
| Facturation automatisée clients SEDANA | Manuel / phase 2 |
| App mobile Portal | Web admin suffisant v1 |
| Chatbot IA générique | Chaque client garde son bot |

## Acteurs

```mermaid
flowchart LR
    U[Utilisateur WhatsApp] --> WABA[Numéro WABA SEDANA]
    WABA --> HUB[SEDANA WA Hub]
    HUB --> R[Backend Rossignol]
    HUB --> S[Backend SEED]
    HUB --> A[Backend AYAEL]
    ADM[Admin SEDANA] --> PORTAL[WA Portal]
    ADM360[Admin 360dialog] --> HUB
```

| Acteur | Rôle |
|--------|------|
| **Utilisateur final** | Envoie MENU, RESERVER, codes OTP depuis son téléphone |
| **SEDANA Ops** | Gère tenants, tunnel, clés API, monitoring |
| **Admin client** | Configure son parcours sur **son** serveur (salles Rossignol, etc.) |
| **360dialog / Meta** | BSP, facturation messages template, conformité WABA |

## Commandes utilisateur (référence)

| Commande | Contexte | Effet |
|----------|----------|-------|
| `MENU` / `AIDE` | Pas de tenant en session | Menu global ou demande de code |
| `GLOBAL MENU` | Toujours | Reset → menu global SEDANA |
| `ROSSIGNOL` | Début | Sélectionne Rossignol, affiche menu client |
| `ROSSIGNOL MENU` | Début | Idem |
| `ROSSIGNOL RESERVER` | Début ou session Rossignol | Démarre réservation |
| `RESERVER` | Session Rossignol active | Continue sans préfixe |
| `ANNULER` | Session active | Annule parcours en cours |
| `CODE 123456` | OTP en cours | Vérification code |