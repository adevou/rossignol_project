# Sessions et routage

## Machine à états - session hub (légère)

```mermaid
stateDiagram-v2
    [*] --> CheckConsent: message entrant
    CheckConsent --> PendingConsent: pas accepté
    PendingConsent --> CheckConsent: accepté sur /wa/consent
    CheckConsent --> CheckLang: accepté
    CheckLang --> PickLang: langue absente
    PickLang --> CheckLang: langue choisie
    CheckLang --> NoTenant: langue OK
    NoTenant --> TenantSelected: CODE / 1 / 2 / ROSSIGNOL
    TenantSelected --> InFlow: forward métier
    InFlow --> TenantSelected: fin / idle
    TenantSelected --> NoTenant: PLUS
    InFlow --> NoTenant: PLUS
```

> Les états métier (`choose_salle`, `awaiting_otp`…) sont sur la **session client** (Rossignol), pas sur le hub.

## Algorithme de routage (production)

```
1. RECEIVE webhook (from, text, message_id, type)
2. session ← get_or_create(phone)
3. IF enforce_consent AND NOT accepted:
       RETURN consent_required_messages()   # stop ici
4. IF STOP keyword: suspend consent; RETURN optout
5. IF NOT session.lang:
       pending_inbound ← text; RETURN language_pick
6. record_inbound(phone)   # fenêtre 24h
7. IF PLUS / global menu: clear tenant; RETURN plus_service_messages
8. tenant_msg, body ← parse_prefix(text)
9. IF NOT tenant: resolve_tenant_index(body)  # 1, 2, 3…
10. IF NOT tenant: RETURN tenant_required_messages
11. IF tenant.backend_url:
        response ← POST {backend_url}/api/v1/whatsapp/incoming
        RETURN response.messages
12. ELSE: RETURN backend_missing
```

## Règles de préfixe

| Entrée | `tenant_msg` | `body` forwardé |
|--------|----------------|-----------------|
| `ROSSIGNOL MENU` | ROSSIGNOL | `MENU` |
| `ZENA MENU` | ZENA | `MENU` |
| `1` | (index menu) | `MENU` |
| `PLUS` | - | menu global (pas de forward) |
| `MENU` (tenant actif) | - | `MENU` |

## Champs session hub

| Champ | Description |
|-------|-------------|
| `phone` | Numéro normalisé `+228…` |
| `lang` | `fr` / `en` |
| `tenant_code` | Client actif (ROSSIGNOL, ZENA…) |
| `hub_session_id` | UUID correlation forward |
| `pending_inbound` | Message en attente (choix langue) |
| `client_session_state` | État renvoyé par le backend |
| `state` | `idle`, `tenant_bound`, `completed` |

## Persistance session

| Événement | Action |
|-----------|--------|
| Choix langue | `write({ lang })` |
| Sélection tenant | `set_tenant(code)` → `tenant_bound` |
| PLUS | `cancel()` + `clear_tenant()` |
| Inactivité 30 min | Cron → `idle`, tenant effacé |

## Routage par client (production)

| tenant_code | backend_url | Module métier |
|-------------|-------------|---------------|
| `ROSSIGNOL` | `https://api-rossignol.sedana.cc` | `sedana_baileys` + `rossignol_booking` |
| `ZENA` | `http://host.docker.internal:9610` | ZENA API |
| `METEO` | (local hub) | `plus_weather_wa` |

## Mode fédéré (actuel)

| Critère | Valeur |
|---------|--------|
| `backend_url` | HTTPS (ou host.docker.internal) renseigné |
| Bot métier | Odoo client distant |
| Clé 360dialog | Hub uniquement |
| Headers forward | `X-API-Key`, `X-Tenant-Code`, `X-Hub-Session-Id`, `X-Hub-Lang` |

## Déduplication (phase 2)

Meta peut renvoyer le même webhook. Stocker `message_id` / `wamid` traités (TTL 24h).