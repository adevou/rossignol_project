# Périmètre fonctionnel

## In scope (production juin 2026)

### Hub SEDANA

| ID | Fonctionnalité | Priorité | Statut |
|----|----------------|----------|--------|
| H-01 | Réception webhook 360dialog (GET verify + POST messages) | P0 | ✅ |
| H-02 | Registre des **tenants** (code, nom, URL backend, clés API) | P0 | ✅ |
| H-03 | **Session** par numéro (`phone`) + `tenant_code` + `lang` | P0 | ✅ |
| H-04 | Menu **SEDANA PLUS** (liste clients actifs) | P0 | ✅ |
| H-05 | Préfixe commande `{CODE} {COMMANDE}` (ex. `ROSSIGNOL MENU`) | P0 | ✅ |
| H-06 | Commande **PLUS** - reset session, menu global | P0 | ✅ |
| H-07 | Relance si identifiant absent (« établissement requis ») | P0 | ✅ |
| H-08 | Forward HTTP vers backend client avec payload normalisé | P0 | ✅ |
| H-09 | Envoi réponses via API Cloud (`POST /messages`) | P0 | ✅ |
| H-10 | Logs entrants / sortants / erreurs par tenant | P1 | ✅ |
| H-11 | **Consentement CGU** (`/wa/consent`, `STOP`) | P0 | ✅ |
| H-12 | **Choix langue** FR / EN (boutons interactifs) | P0 | ✅ |
| H-13 | **Fenêtre service 24h** (garde-fou envois proactifs) | P1 | ✅ |
| H-14 | Pages publiques `/wa/*` (consent, services, OTP, paiement) | P1 | ✅ |
| H-15 | API outbound backend (`/api/v1/whatsapp/outbound`) | P1 | ✅ |
| H-16 | Tenant **METEO** hub-local (`plus_weather_wa`) | P2 | ✅ |

### Portal admin (Odoo hub)

| ID | Fonctionnalité | Priorité | Statut |
|----|----------------|----------|--------|
| P-01 | CRUD tenants + liens (`tenant_link`) | P1 | ✅ |
| P-02 | Configuration webhook 360dialog | P0 | ✅ |
| P-03 | Vue sessions actives par téléphone | P2 | ✅ |
| P-04 | Consentements CGU (pending / accepted / suspended) | P1 | ✅ |
| P-05 | Fenêtres service 24h par numéro | P1 | ✅ |
| P-06 | Portal PWA `/wa/services` (liste clients, contact) | P1 | ✅ |
| P-07 | API admin (`/api/v1/whatsapp/tenants`, sessions…) | P1 | ✅ |
| P-08 | Gestion templates WABA par tenant | P2 | ⏳ |

### Client métier (ex. Rossignol)

| ID | Fonctionnalité | Priorité | Statut |
|----|----------------|----------|--------|
| C-01 | Endpoint `POST /api/v1/whatsapp/incoming` | P0 | ✅ |
| C-02 | Bot réservation guidé (salles, OTP, paiement) | P0 | ✅ |
| C-03 | Réponses structurées JSON → hub | P0 | ✅ |
| C-04 | **Non inclusion** config 360dialog dans install Rossignol | P0 | ✅ |
| C-05 | Support `location` + `X-Hub-Lang` (itinéraire Rossignol) | P1 | ✅ |
| C-06 | Envoi proactif via hub (`/api/v1/whatsapp/outbound`) | P1 | ✅ |

## Out of scope (v1)

| Exclusion | Raison |
|-----------|--------|
| Baileys en production | Compte Meta restreint ; non supporté BSP |
| Multi-numéro WABA automatisé | Phase ultérieure |
| Facturation automatisée clients SEDANA | Manuel / phase 2 |
| App mobile Portal native | PWA `/wa/services` suffisante |
| Chatbot IA générique | Chaque client garde son bot |

## Acteurs

```mermaid
flowchart LR
    U[Utilisateur WhatsApp] --> WABA[Numéro WABA SEDANA]
    WABA --> GW[dialog360-gateway]
    GW --> HUB[SEDANA WA Hub]
    HUB --> R[Backend Rossignol]
    HUB --> Z[Backend ZENA]
    HUB --> M[METEO hub-local]
    ADM[Admin SEDANA] --> PORTAL[Odoo + /wa/services]
    ADM360[Admin 360dialog] --> GW
```

| Acteur | Rôle |
|--------|------|
| **Utilisateur final** | Accepte CGU, choisit langue, navigue PLUS → client |
| **SEDANA Ops** | Gère tenants, tunnel, clés API, consentements, monitoring |
| **Admin client** | Configure son parcours sur **son** serveur (salles Rossignol, etc.) |
| **360dialog / Meta** | BSP, facturation messages template, conformité WABA |

## Commandes utilisateur (référence)

| Commande | Contexte | Effet |
|----------|----------|-------|
| *(premier message)* | Consentement absent | Lien `/wa/consent` |
| `STOP` / `ARRET` | Toujours | Suspension consentement |
| `LANG FR` / `LANG EN` | Langue définie | Change la langue |
| `PLUS` / `MENU` | Pas de tenant en session | Menu SEDANA PLUS |
| `ROSSIGNOL` | Début | Sélectionne Rossignol, affiche menu client |
| `1` / `2` | Menu PLUS ou client | Sélection par index |
| `ROSSIGNOL RESERVER` | Début ou session Rossignol | Démarre réservation |
| `RESERVER` | Session Rossignol active | Continue sans préfixe |
| `ANNULER` | Session active | Annule parcours en cours |
| `CODE 123456` | OTP en cours | Vérification code |