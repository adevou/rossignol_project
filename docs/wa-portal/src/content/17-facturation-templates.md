# Facturation et templates Meta

## Modèle tarifaire Meta (depuis juillet 2025)

Facturation **à la message template livrée** - pas aux messages texte libres dans la fenêtre service.

## Fenêtres gratuites

| Fenêtre | Durée | Messages gratuits |
|---------|-------|-------------------|
| **Customer Service Window (CSW)** | 24h après message **utilisateur** | Texte, images, utility templates, location |
| **Free Entry Point (FEP)** | 72h après clic pub / CTA Page | Tous types |

## Suivi fenêtre dans le hub

Le modèle `sedana.whatsapp.messaging.window` trace par numéro :

| Champ | Usage |
|-------|-------|
| `window_state` | `open` / `closed` |
| `window_open_until` | Fin de la CSW |
| `last_inbound_at` | Dernier message utilisateur |
| `service_outbound_in_window` | Compteur envois service |
| `blocked_outbound_count` | Envois bloqués (fenêtre fermée) |
| `tier_remaining` | Quota tier Meta |

Configuration ICP : `sedana_whatsapp.enforce_service_window`.

- **Réponses webhook** : `skip_window_check=True` (toujours autorisées)
- **Envois proactifs** (`/api/v1/whatsapp/outbound`) : contrôle actif

API consultation : `GET /api/v1/whatsapp/messaging-window?phone=…`

Admin Odoo : menu **Fenêtres service 24 h**.

## Coûts templates (hors fenêtre gratuite)

| Catégorie | Facturation typique |
|-----------|---------------------|
| **Marketing** | Toujours facturé (sauf FEP) |
| **Utility** | Facturé hors CSW et FEP |
| **Authentication** | Facturé hors FEP ; dégressif par volume |

Tarifs selon **pays du destinataire** (`+228` → zone Afrique / Rest of Africa). Consulter :

- [WhatsApp Platform Pricing](https://business.whatsapp.com/products/platform-pricing)
- Grille CSV Meta (USD/EUR)

## Impact SEDANA WA Portal

| Scénario | Coût Meta |
|----------|-----------|
| Bot Rossignol répond `MENU` dans 24h | **Gratuit** (texte) |
| Parcours `RESERVER` complet dans 24h | **Gratuit** (texte) |
| Partage position + itinéraire dans 24h | **Gratuit** (location) |
| OTP texte dans 24h | **Gratuit** |
| Relance J+3 « Réservez chez Rossignol » | **Template marketing** → payant |
| OTP template hors 24h | **Authentication** → payant |
| Notification proactive hors CSW | Bloquée par hub (`SERVICE_WINDOW_CLOSED`) |

## Coûts 360dialog (BSP)

| Poste | Montant pilote |
|-------|----------------|
| Abonnement canal | €49/mois |
| Messages Meta | Recharge prépayée (auto-recharge) |
| Marketing via `/messages` standard | +7 % vs Marketing Messages API |

## Recommandations SEDANA

1. **Privilégier réponses texte** dans la CSW (bot actuel)
2. **Templates** uniquement pour : OTP hors 24h, relances marketing opt-in, confirmations post-24h
3. **Activer auto-recharge** 360dialog (solde €0 bloque l'envoi)
4. **Consulter la fenêtre** avant envoi proactif (`messaging-window` API)
5. **Facturer les clients** SEDANA au forfait + pass-through messages (grille interne)

## Suivi conso (portal phase 2)

| Métrique | Source |
|----------|--------|
| Templates envoyés / catégorie | Webhook `statuses` + API 360dialog |
| Coût estimé | Hub 360dialog billing API |
| Par tenant | Tag `tenant_code` sur chaque envoi |
| Fenêtres fermées | `blocked_outbound_count` par numéro |