# Sessions et routage

## Machine à états — session hub

```mermaid
stateDiagram-v2
    [*] --> NoTenant: premier message
    NoTenant --> TenantSelected: CODE ou CODE MENU
    TenantSelected --> InFlow: RESERVER / commande métier
    InFlow --> InFlow: étapes bot
    InFlow --> TenantSelected: fin parcours / idle
    TenantSelected --> NoTenant: GLOBAL MENU
    InFlow --> NoTenant: GLOBAL MENU
    InFlow --> TenantSelected: ANNULER
```

## Algorithme de routage (pseudo-code)

```
1. RECEIVE webhook message (from, text, message_id)
2. session ← get_or_create(phone)
3. tenant_msg, body ← parse_prefix(text)
4. IF body matches GLOBAL MENU:
       session.clear_tenant()
       RETURN global_menu()
5. IF tenant_msg:
       session.set_tenant(tenant_msg.code)
       IF body empty: RETURN client_menu(tenant_msg)
6. IF NOT session.tenant_code AND NOT session.in_flow():
       RETURN tenant_required_prompt()
7. tenant ← session.tenant
8. IF tenant.backend_url:
       response ← HTTP POST tenant.backend_url/incoming
       RETURN send_messages(phone, response.messages)
9. ELSE:
       RETURN local_bot.handle(phone, body, tenant)
```

## Règles de préfixe

| Entrée | `tenant_msg` | `body` |
|--------|----------------|--------|
| `ROSSIGNOL MENU` | ROSSIGNOL | `MENU` |
| `rossignol reserver` | ROSSIGNOL | `reserver` |
| `MENU` | — | `MENU` |
| `GLOBAL MENU` | — | traité avant parse |
| `1` (en choix salle) | — | `1` |

## Persistance session

| Événement | Action DB |
|-----------|-----------|
| Sélection tenant | `write({ tenant_code })` |
| GLOBAL MENU | `tenant_code = False`, `cancel()` si in_flow |
| Changement tenant | `cancel()` puis nouveau `tenant_code` |
| Inactivité 30 min | Cron expire session (existant Rossignol) |

## Routage par client (cible)

| tenant_code | backend_url | Module métier |
|-------------|-------------|---------------|
| `ROSSIGNOL` | `https://api-rossignol.sedana.cc` | `rossignol_booking` + bot |
| `SEED` | `https://api-messages.seed.tg` | API SEED (custom) |
| `SEDANA` | `https://wa-api.sedana.cc` | Support interne |
| `AYAEL` | `https://api-ayael.sedana.cc` | À définir |

## Mode local vs fédéré

| Critère | Local (pilote) | Fédéré |
|---------|----------------|--------|
| `backend_url` | Vide | HTTPS renseigné |
| Où tourne le bot Rossignol | Même Odoo que webhook | Odoo Rossignol distant |
| Clé 360dialog | Hub uniquement | Hub uniquement |
| Latence | Minimale | +1 hop HTTP |

## Déduplication (phase 2)

Meta peut renvoyer le même webhook. Stocker `message_id` traités (Redis ou table log) avec TTL 24h.