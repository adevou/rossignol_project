# Intégrations

## SEED Messages - SMS + Email (unifié)

**Fournisseur :** [SEED Messages](https://messages.seed.tg/developers/endpoints)  
**Documentation API :** https://messages.seed.tg/developers/endpoints

SEED Messages remplace NGH comme passerelle unique pour **SMS et emails transactionnels** via la même clé API (`X-API-Key`).

### Endpoints utilisés

| Canal | Méthode | Route | Auth |
|-------|---------|-------|------|
| SMS | `POST` | `/v1/messages` | `X-API-Key` |
| Email | `POST` | `/v1/emails` | `X-API-Key` |

### Exemple SMS

```json
POST https://api-messages.seed.tg/v1/messages
X-API-Key: lks_live_xxxxxxxxxxxxx

{
  "to": "+22890123456",
  "sender": "ROSSIGNOL",
  "text": "Votre réservation RES/2026/0001 est confirmée.",
  "country": "TG"
}
```

### Exemple Email

```json
POST https://api-messages.seed.tg/v1/emails
X-API-Key: lks_live_xxxxxxxxxxxxx

{
  "to": "client@example.com",
  "from_email": "noreply@rossignol-karaoke.com",
  "subject": "Confirmation réservation - Rossignol Karaoke",
  "text": "Votre réservation est confirmée.",
  "html": "<p>Votre réservation est <strong>confirmée</strong>.</p>"
}
```

## Configuration

### Back-office Odoo

**Menu :** Rossignol Booking → Configuration → **SEED Messages (SMS & Email)**

| Paramètre | Description |
|-----------|-------------|
| Activer les notifications | Master switch |
| URL API | `https://api-messages.seed.tg` (défaut) |
| Clé API | Clé `lks_live_…` créée sur le portail SEED |
| Sender ID SMS | Ex. `ROSSIGNOL` (doit être approuvé) |
| Email expéditeur | Adresse vérifiée (`from_email`) |
| Email administrateur | Alertes nouvelles réservations |
| Envoyer SMS / emails | Activer chaque canal séparément |
| Pays SMS | `TG` (Togo) |

### Variables d'environnement (Docker)

```bash
SEED_MESSAGES_ENABLED=true
SEED_MESSAGES_API_URL=https://api-messages.seed.tg
SEED_MESSAGES_API_KEY=lks_live_xxxxxxxxxxxxx
SEED_MESSAGES_SMS_SENDER=ROSSIGNOL
SEED_MESSAGES_EMAIL_FROM=noreply@rossignol-karaoke.com
SEED_MESSAGES_ADMIN_EMAIL=lerossignolkaraoke@gmail.com
SEED_MESSAGES_ENABLE_SMS=true
SEED_MESSAGES_ENABLE_EMAIL=true
SEED_MESSAGES_COUNTRY=TG
```

> Les paramètres Odoo (back-office) ont priorité sur les variables d'environnement si renseignés.

### Obtenir une clé API

1. Créer un compte sur https://messages.seed.tg
2. **API Keys** → `POST /v1/api-keys` avec scopes `sms:send`, `email:send`
3. Copier la clé `lks_live_…` (affichée une seule fois)
4. Approuver un **Sender ID** (`POST /v1/sender-ids`)
5. Vérifier un **domaine email** (`POST /v1/email-domains`)

## Notifications automatiques

| Événement | SMS client | Email client | Email admin |
|-----------|------------|--------------|-------------|
| Création réservation (API) | ✅ | ✅ | ✅ |
| Confirmation (admin) | ✅ | ✅ | - |
| Annulation | ✅ | ✅ | - |

### Implémentation

Service Odoo : `rossignol.seed.messages` (`models/seed_messages.py`)

```mermaid
flowchart LR
    A[Événement réservation] --> B[rossignol.seed.messages]
    B --> C[POST /v1/messages]
    B --> D[POST /v1/emails]
    C --> E[Client SMS]
    D --> F[Client Email]
    B --> G[POST /v1/emails admin]
```

Les erreurs d'envoi sont **journalisées** sans bloquer la réservation.

## Autres intégrations

| Intégration | Priorité | Statut |
|-------------|----------|--------|
| SEED Messages (SMS + Email) | Haute | ✅ Implémenté |
| Paiement TMoney / Flooz | Moyenne | ❌ À faire |
| WhatsApp Business | Basse | ❌ Optionnel |
| Google Calendar | Basse | ❌ À faire |
| Swagger/OpenAPI | Moyenne | ❌ À faire |