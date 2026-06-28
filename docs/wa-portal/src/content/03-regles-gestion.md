# Règles de gestion

## RG-00 - Consentement CGU

| Règle | Description |
|-------|-------------|
| RG-00.1 | Tout numéro **nouveau** doit accepter les CGU avant tout traitement |
| RG-00.2 | Message bilingue + CTA vers `https://wa-portal.sedana.cc/wa/consent?t={token}` |
| RG-00.3 | Acceptation sur la page → état `accepted` + envoi choix langue sur WhatsApp |
| RG-00.4 | `STOP`, `ARRET`, `UNSUBSCRIBE` → état **suspendu** ; aucun message traité |
| RG-00.5 | Config ICP `sedana_whatsapp.enforce_consent` (défaut `true` en prod) |
| RG-00.6 | Numéros préexistants : migration rétroactive (`migrate_consent_existing.xml`) |
| RG-00.7 | Réponses webhook : `skip_consent_check=True` pour messages de consentement eux-mêmes |

## RG-00b - Langue

| Règle | Description |
|-------|-------------|
| RG-00b.1 | Après consentement, si `session.lang` absent → boutons FR / EN |
| RG-00b.2 | Le message entrant est mis en attente (`pending_inbound`) puis rejoué |
| RG-00b.3 | Changement ultérieur : `LANG FR` ou `LANG EN` |
| RG-00b.4 | La langue est transmise au backend via header `X-Hub-Lang` et champ `lang` |

## RG-01 - Identification du tenant

| Règle | Description |
|-------|-------------|
| RG-01.1 | Le **code tenant** est en **MAJUSCULES** sans espace (`ROSSIGNOL`, `ZENA`, `METEO`) |
| RG-01.2 | Format message : `{CODE} {RESTE}` - le premier mot est testé contre le registre tenants |
| RG-01.3 | Si le premier mot est un code valide, il est **consommé** ; le reste est la commande |
| RG-01.4 | Code seul (`ROSSIGNOL`) = équivalent à `{CODE} MENU` |
| RG-01.5 | Sélection par index (`1`, `2`…) depuis le menu PLUS ou menu client |

## RG-02 - Session utilisateur

| Règle | Description |
|-------|-------------|
| RG-02.1 | Une session est identifiée par **`phone`** (numéro WhatsApp normalisé, ex. `22892146591`) |
| RG-02.2 | Champ `tenant_code` mémorise le client actif |
| RG-02.3 | Champ `lang` mémorise la langue (`fr` / `en`) |
| RG-02.4 | Tant que `tenant_code` est défini et que l'utilisateur n'envoie pas **PLUS**, le préfixe est **optionnel** |
| RG-02.5 | TTL session hub : **30 minutes** d'inactivité (`last_activity`) |
| RG-02.6 | Changer de tenant en plein parcours : **annuler** le parcours en cours puis appliquer le nouveau code |
| RG-02.7 | Le backend peut demander la libération du tenant via `release_hub_tenant: true` |

## RG-03 - SEDANA PLUS (menu global)

| Règle | Description |
|-------|-------------|
| RG-03.1 | `PLUS`, `+`, `menu global`, `sedana menu`, `MENU` sans tenant → menu SEDANA PLUS |
| RG-03.2 | Efface `tenant_code` et affiche la liste des clients actifs |
| RG-03.3 | Après PLUS, l'utilisateur doit re-sélectionner un client |
| RG-03.4 | Tenant **METEO** : traité localement sur le hub (pas de `backend_url`) |

## RG-04 - Message sans identifiant

| Règle | Description |
|-------|-------------|
| RG-04.1 | Si `tenant_code` vide et commande métier (`MENU`, `RESERVER`, …) → message **« Identifiant établissement requis »** |
| RG-04.2 | Le message liste les codes actifs : `• ROSSIGNOL - Rossignol Karaoké` |
| RG-04.3 | `ANNULER` reste accepté même sans tenant (no-op ou message d'aide) |

## RG-05 - Routage backend

| Règle | Description |
|-------|-------------|
| RG-05.1 | Chaque tenant possède `backend_url` (base HTTPS) et clés API (`tenant_api_key`) |
| RG-05.2 | Le hub forward : `POST {backend_url}/api/v1/whatsapp/incoming` |
| RG-05.3 | Si `backend_url` vide → traitement **local** (ex. METEO sur le hub) |
| RG-05.4 | Timeout forward : **30 s** ; en échec → message utilisateur « Service temporairement indisponible » |
| RG-05.5 | Headers : `X-API-Key`, `X-Tenant-Code`, `X-Hub-Lang` |
| RG-05.6 | Payload inclut `location` si message de type position WhatsApp |

## RG-06 - Envoi sortant

| Règle | Description |
|-------|-------------|
| RG-06.1 | Production 360dialog : `POST https://waba-v2.360dialog.io/messages` |
| RG-06.2 | Sandbox : `POST https://waba-sandbox.360dialog.io/v1/messages` |
| RG-06.3 | On ne peut pas répondre au **numéro WABA lui-même** (tests depuis un autre téléphone) |
| RG-06.4 | Réponses webhook entrant : `skip_window_check=True` (réponse immédiate) |
| RG-06.5 | Envois **proactifs** (API `/outbound`) : contrôle fenêtre 24h + consentement actifs |
| RG-06.6 | Types supportés : `text`, `image`, `location`, `interactive`, `interactive_location_request`… |

## RG-07 - Fenêtre service 24h

| Règle | Description |
|-------|-------------|
| RG-07.1 | Chaque message **entrant** prolonge la fenêtre (`record_inbound`) |
| RG-07.2 | Messages **service** autorisés dans la fenêtre ouverte |
| RG-07.3 | Hors fenêtre : envoi proactif bloqué (code `SERVICE_WINDOW_CLOSED`) |
| RG-07.4 | Config ICP `sedana_whatsapp.enforce_service_window` (prod : `false` après correctif v16.0.1.21) |
| RG-07.5 | Backends peuvent consulter l'état via `GET /api/v1/whatsapp/messaging-window` |

## RG-08 - Séparation produit Rossignol

| Règle | Description |
|-------|-------------|
| RG-08.1 | L'install **Rossignol Booking** n'inclut **plus** la config 360dialog |
| RG-08.2 | Rossignol expose uniquement la logique bot + endpoint incoming signé |
| RG-08.3 | La clé `D360-API-KEY` reste **uniquement** sur le hub SEDANA |
| RG-08.4 | Rossignol envoie via hub : `POST wa-api.sedana.cc/api/v1/whatsapp/outbound` |

## RG-09 - Numéros et tests

| Règle | Description |
|-------|-------------|
| RG-09.1 | Tests fonctionnels depuis un **téléphone différent** du numéro WABA |
| RG-09.2 | Exemple valide : `+228 92 14 65 91` → numéro SEDANA `+228 70 42 21 48` |
| RG-09.3 | Sandbox 360dialog : numéro test lié via `START` au numéro sandbox |