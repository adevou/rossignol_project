# -*- coding: utf-8 -*-
import json
import logging
import re
from datetime import datetime, timedelta, date

from odoo import api, fields, models
from odoo.exceptions import ValidationError

from odoo.addons.rossignol_booking.models.creneaux_hold import CreneauxHold
from .whatsapp_creneaux import WhatsAppCreneauxHelper, DUREES_HEURES

_logger = logging.getLogger(__name__)

JOURS_FR = ['Lun', 'Mar', 'Mer', 'Jeu', 'Ven', 'Sam', 'Dim']
MOIS_FR = [
    '', 'janv.', 'févr.', 'mars', 'avr.', 'mai', 'juin',
    'juil.', 'août', 'sept.', 'oct.', 'nov.', 'déc.',
]


class WhatsAppBot(models.AbstractModel):
    _name = 'sedana.whatsapp.bot'
    _description = 'Bot WhatsApp Rossignol Booking'

    @api.model
    def handle_incoming(self, phone, text, jid=None, channel=None):
        """Entrée hub — délègue au routeur SEDANA."""
        return self.env['sedana.whatsapp.router'].sudo().route_inbound(
            phone, text, channel=channel, jid=jid,
        )

    @api.model
    def handle_client_incoming(self, phone, text, tenant=None, session=None, jid=None, channel=None):
        """Logique métier client (sans routage hub)."""
        normalized = self.env['sedana.otp.verification'].normalize_phone(phone) if phone else False
        Session = self.env['sedana.whatsapp.session'].sudo()
        if not session:
            session = Session.get_or_create(normalized, jid=jid, channel=channel)
        if tenant and tenant.code:
            session.set_tenant(tenant.code)
        else:
            tenant = session.get_tenant()

        body = (text or '').strip()
        body_lower = body.lower()
        hub_idle = Session._hub_idle_states()
        in_flow = session.state not in hub_idle

        if session.state == 'tenant_intro':
            return self._handle_tenant_intro(session, body, tenant)

        if session.state == 'tenant_menu':
            routed = self._handle_tenant_menu_choice(session, body, tenant)
            if routed is not None:
                return routed

        if self._wants_pay(body_lower) or self._parse_reservation_ref(body):
            return self._handle_pay_command(session, tenant, body)

        if body_lower in ('menu', 'aide', 'help', 'bonjour', 'salut', 'hi', 'hello'):
            if tenant and session.state in ('tenant_menu', 'idle', 'completed'):
                return [self._msg_text(self._tenant_numbered_menu_text(tenant))]
            return [self._msg_text(self._menu_text(tenant))]

        if body_lower in ('annuler', 'cancel', 'stop', 'quit'):
            session.cancel()
            if tenant:
                session.write({'state': 'tenant_menu'})
                return [self._msg_text(
                    "Réservation annulée.\n\n"
                    + self._tenant_numbered_menu_text(tenant)
                )]
            return [self._msg_text(self._tenant_required_text())]

        if tenant and session.state in ('idle', 'completed') and not in_flow:
            choice = self._handle_tenant_menu_choice(session, body, tenant)
            if choice is not None:
                return choice

        if not tenant and not in_flow:
            return [self._msg_text(self._tenant_required_text())]

        if not tenant:
            return [self._msg_text(self._tenant_required_text(in_flow=True))]

        if self._wants_reservation(body_lower) and session.state not in ('tenant_intro',):
            session.cancel()
            session = Session.get_or_create(normalized, jid=jid, channel=channel)
            session.set_tenant(tenant.code)
            result = session.start_booking()
            if result == 'otp_sent':
                return [self._msg_text(
                    f"*{tenant.name}* — code de vérification envoyé sur WhatsApp.\n"
                    "Répondez *CODE 123456* (remplacez par votre code).\n"
                    "Tapez *ANNULER* pour arrêter."
                )]
            return self._step_choose_salle(session)

        if body_lower.startswith('code ') or body_lower.startswith('otp '):
            return self._handle_otp_code(session, body)

        sync = session.refresh_creneaux()
        if sync == 'slot_lost':
            return [
                self._msg_text(
                    "Le créneau sélectionné n'est plus disponible (prise en temps réel).\n"
                    "Choisissez une nouvelle date :"
                ),
                *self._step_choose_date(session),
            ]

        handlers = {
            'awaiting_otp': self._handle_awaiting_otp,
            'choose_salle': self._handle_choose_salle,
            'choose_date': self._handle_choose_date,
            'choose_time': self._handle_choose_time,
            'choose_duration': self._handle_choose_duration,
            'choose_persons': self._handle_choose_persons,
            'choose_name': self._handle_choose_name,
            'recap': self._handle_recap,
            'awaiting_payment': self._handle_awaiting_payment,
            'payment_pending': self._handle_payment_pending,
        }
        if body_lower in ('salles', 'salle', 'rooms'):
            return [self._msg_text(self._salles_list_text(tenant))]

        handler = handlers.get(session.state)
        if handler:
            return handler(session, body)

        return [self._msg_text(self._unknown_command_text(tenant))]

    # --- Helpers messages ---

    @api.model
    def _get_reply_jid(self, phone):
        if not phone:
            return None
        normalized = self.env['sedana.otp.verification'].normalize_phone(phone)
        session = self.env['sedana.whatsapp.session'].sudo().search([
            ('phone', '=', normalized),
            ('active', '=', True),
            ('whatsapp_jid', '!=', False),
        ], limit=1)
        return session.whatsapp_jid if session else None

    @api.model
    def _wants_pay(self, body_lower):
        return body_lower in ('payer', 'paiement', 'pay', '4') or body_lower.startswith('payer ')

    @api.model
    def _parse_reservation_ref(self, body):
        text = (body or '').strip().upper()
        text = text.replace('PAYER', '').strip()
        match = re.search(r'RES[/\-\s]?(\d{4})[/\-\s]?(\d+)', text, re.IGNORECASE)
        if match:
            return f"RES/{match.group(1)}/{match.group(2).zfill(5)}"
        if text.startswith('RES/'):
            return text.split()[0]
        return None

    @api.model
    def _normalize_phone_digits(self, phone):
        return re.sub(r'\D', '', phone or '')

    @api.model
    def _reservation_belongs_to_phone(self, reservation, phone):
        client_phone = self._normalize_phone_digits(reservation.client_id.telephone)
        session_phone = self._normalize_phone_digits(phone)
        return bool(client_phone and session_phone and client_phone.endswith(session_phone[-8:]))

    @api.model
    def _format_reservation_summary(self, reservation):
        debut = reservation.date_debut.strftime('%d/%m/%Y %H:%M')
        fin = reservation.date_fin.strftime('%H:%M')
        return (
            f"Réf. *{reservation.reference}*\n"
            f"Salle : {reservation.salle_id.name}\n"
            f"Date : {debut} → {fin}\n"
            f"Montant : *{self._format_price(reservation.montant_total)}*"
        )

    @api.model
    def _find_reservation_for_payment(self, session, body, tenant):
        ref = self._parse_reservation_ref(body)
        Reservation = self.env['rossignol.reservation'].sudo()
        if ref:
            reservation = Reservation.search([('reference', '=', ref)], limit=1)
            if not reservation:
                return None, f"Réservation *{ref}* introuvable."
            if not self._reservation_belongs_to_phone(reservation, session.phone):
                return None, "Cette réservation n'est pas associée à votre numéro."
            if reservation.state == 'cancelled':
                return None, f"Réservation *{ref}* annulée."
            if reservation.state in ('confirmed', 'done'):
                return None, f"Réservation *{ref}* déjà confirmée."
            if reservation.state != 'pending':
                return None, f"Réservation *{ref}* non payable."
            return reservation, None
        if session.reservation_id and session.reservation_id.state == 'pending':
            return session.reservation_id, None
        return None, (
            "Indiquez la référence : *PAYER RES/2026/00001*\n"
            "Ou tapez *4* si vous venez de réserver."
        )

    @api.model
    def _get_or_create_payment(self, session, reservation):
        Payment = self.env['sedana.payment.session'].sudo()
        now = fields.Datetime.now()
        existing = Payment.search([
            ('reservation_id', '=', reservation.id),
            ('state', '=', 'pending'),
            ('expires_at', '>', now),
        ], limit=1)
        if existing:
            return existing
        Payment.search([
            ('reservation_id', '=', reservation.id),
            ('state', '=', 'pending'),
        ]).write({'state': 'expired'})
        return Payment.create({
            'reservation_id': reservation.id,
            'phone': session.phone,
            'amount': reservation.montant_total,
            'whatsapp_session_id': session.id,
        })

    @api.model
    def _send_payment_link(self, session, reservation, tenant):
        available, reason = WhatsAppCreneauxHelper.is_reservation_slot_still_available(
            self.env, reservation,
        )
        if not available:
            if reservation.state == 'pending':
                reservation.write({
                    'state': 'cancelled',
                    'motif_annulation': reason or 'Créneau indisponible',
                })
            session.write({
                'state': 'tenant_menu',
                'reservation_id': False,
                'payment_id': False,
            })
            return [self._msg_text(
                f"*{reason}*\n\n"
                "La réservation a été annulée. Tapez *1* pour réserver un autre créneau."
            )]

        payment = self._get_or_create_payment(session, reservation)
        payment_url = self._payment_url(payment.reference, tenant=tenant)
        session.write({
            'state': 'payment_pending',
            'reservation_id': reservation.id,
            'payment_id': payment.id,
        })
        return [self._msg_text(
            f"*Paiement — {reservation.reference}*\n\n"
            f"{self._format_reservation_summary(reservation)}\n\n"
            f"Créneau vérifié — toujours disponible.\n\n"
            f"Payez *{self._format_price(payment.amount)}* ici :\n"
            f"{payment_url}\n\n"
            f"⏱ Lien valide 30 minutes.\n"
            f"Conservez votre référence *{reservation.reference}* pour revenir payer plus tard."
        )]

    @api.model
    def _handle_pay_command(self, session, tenant, body):
        reservation, err = self._find_reservation_for_payment(session, body, tenant)
        if err:
            return [self._msg_text(err)]
        return self._send_payment_link(session, reservation, tenant)

    @api.model
    def _handle_awaiting_payment(self, session, body):
        tenant = session.get_tenant()
        body_lower = (body or '').strip().lower()
        if body_lower in ('annuler', 'cancel'):
            if session.reservation_id and session.reservation_id.state == 'pending':
                session.reservation_id.write({
                    'state': 'cancelled',
                    'motif_annulation': 'Annulation client WhatsApp',
                })
            session.write({
                'state': 'tenant_menu',
                'reservation_id': False,
                'payment_id': False,
            })
            return [self._msg_text(
                "Réservation annulée.\n\n" + self._tenant_numbered_menu_text(tenant)
            )]
        if self._wants_pay(body_lower) or body_lower in ('oui', 'ok', 'yes'):
            return self._send_payment_link(session, session.reservation_id, tenant)
        ref = session.reservation_id.reference if session.reservation_id else '—'
        return [self._msg_text(
            f"Réservation *{ref}* en attente de paiement.\n\n"
            f"{self._format_reservation_summary(session.reservation_id)}\n\n"
            "Tapez *PAYER* pour obtenir le lien (disponibilité revérifiée).\n"
            f"Ou *PAYER {ref}* plus tard depuis WhatsApp.\n"
            "*ANNULER* — abandonner cette réservation."
        )]

    @api.model
    def _wants_reservation(self, body_lower):
        if body_lower in ('reserver', 'réserver', 'reservation', 'réservation', 'book'):
            return True
        patterns = (
            r'\b(reserver|réserver|reservation|réservation)\b',
            r'je\s+souhaite\s+faire\s+une?\s+r[eé]servation',
            r'faire\s+une?\s+r[eé]servation',
            r'je\s+veux\s+r[eé]server',
            r'je\s+voudrais\s+r[eé]server',
        )
        return any(re.search(pattern, body_lower) for pattern in patterns)

    @api.model
    def _msg_text(self, text):
        return {'type': 'text', 'text': text}

    @api.model
    def _msg_image(self, image_url, caption=''):
        return {'type': 'image', 'image_url': image_url, 'caption': caption}

    @api.model
    def _config(self, tenant=None):
        cfg = dict(self.env['sedana.baileys.client']._config())
        if tenant:
            if tenant.booking_url:
                cfg['booking_url'] = tenant.booking_url
            if tenant.payment_url:
                cfg['payment_url'] = tenant.payment_url
        return cfg

    @api.model
    def _odoo_base_url(self):
        cfg = self._config()
        return cfg.get('odoo_public_url') or cfg.get('service_url', 'http://web:8069').replace('baileys:3002', 'web:8069')

    @api.model
    def _payment_url(self, ref, tenant=None):
        cfg = self._config(tenant)
        base = (cfg.get('payment_url') or '').strip().rstrip('/')
        if not base or self.env['sedana.baileys.client']._is_local_url(base):
            booking = (cfg.get('booking_url') or '').strip().rstrip('/')
            if booking and not self.env['sedana.baileys.client']._is_local_url(booking):
                base = booking.replace('/reservation', '/paiement')
        if not base or self.env['sedana.baileys.client']._is_local_url(base):
            import os
            base = (os.environ.get('BOOKING_PAYMENT_URL') or 'https://rossignol.sedana.cc/paiement').rstrip('/')
        return f"{base}/{ref}"

    @api.model
    def try_rossignol_entry(self, session, body, body_lower):
        """Raccourcis depuis la page réservation (RESERVER, MENU sans préfixe)."""
        tenant = self.env['sedana.whatsapp.tenant'].get_by_code('ROSSIGNOL')
        if not tenant or not tenant.active:
            return None

        if body_lower in ('rossignol', 'rossignol menu'):
            session.set_tenant(tenant.code)
            return self.enter_tenant_session(session, tenant)

        wants_reserve = self._wants_reservation(body_lower)
        wants_menu = body_lower in ('menu', 'aide', 'help', 'bonjour', 'salut')

        if wants_reserve or wants_menu:
            session.set_tenant(tenant.code)
            session.write({'state': 'tenant_menu'})
            if wants_reserve:
                return self._handle_tenant_menu_choice(session, '1', tenant)
            return [self._msg_text(self._tenant_numbered_menu_text(tenant))]

        return None

    @api.model
    def enter_tenant_session(self, session, tenant):
        """ROSSIGNOL MENU — accueil puis confirmation de session."""
        if session.state in ('choose_salle', 'choose_date', 'choose_time', 'choose_duration',
                             'choose_persons', 'choose_name', 'recap', 'awaiting_payment',
                             'payment_pending', 'awaiting_otp'):
            return [self._msg_text(
                f"*{tenant.name}* — réservation en cours.\n"
                "Tapez *ANNULER* pour arrêter, ou continuez votre choix."
            )]
        if session.state == 'tenant_menu':
            return [self._msg_text(self._tenant_numbered_menu_text(tenant))]
        session.write({'state': 'tenant_intro'})
        return [self._msg_text(self._tenant_intro_text(tenant))]

    @api.model
    def _tenant_intro_text(self, tenant):
        return (
            f"*Bienvenue chez {tenant.name} !*\n\n"
            "Souhaitez-vous démarrer une session WhatsApp ?\n"
            "Une fois confirmé, toutes vos commandes seront pour "
            f"*{tenant.name}* — sans préfixe *{tenant.code}*.\n\n"
            "*1* — Oui, démarrer\n"
            "*2* — Non, retour au menu global (*GLOBAL MENU*)"
        )

    @api.model
    def _tenant_numbered_menu_text(self, tenant=None):
        tenant = tenant or self.env['sedana.whatsapp.tenant'].browse()
        cfg = self._config(tenant)
        title = tenant.name if tenant else 'Assistant'
        return (
            f"*{title}* — Que souhaitez-vous faire ?\n\n"
            "*1* — Réserver une salle\n"
            "*2* — Voir les salles\n"
            "*3* — Menu / Aide\n"
            "*4* — Payer une réservation (*PAYER* ou référence)\n"
            "*0* — Retour menu global (*GLOBAL MENU*)\n\n"
            f"Site web : {cfg.get('booking_url', '')}"
        )

    @api.model
    def _is_yes(self, body_lower):
        return body_lower in ('1', 'oui', 'yes', 'ok', 'o', 'y', 'démarrer', 'demarrer', 'commencer')

    @api.model
    def _is_no(self, body_lower):
        return body_lower in ('2', 'non', 'no', 'n', 'annuler')

    @api.model
    def _handle_tenant_intro(self, session, body, tenant):
        body_lower = (body or '').strip().lower()
        if self._is_yes(body_lower):
            session.write({'state': 'tenant_menu'})
            return [self._msg_text(self._tenant_numbered_menu_text(tenant))]
        if self._is_no(body_lower):
            session.clear_tenant()
            return [self._msg_text(self._global_menu_text())]
        return [self._msg_text(
            self._tenant_intro_text(tenant) + "\n\n"
            "Répondez *1* pour démarrer ou *2* pour annuler."
        )]

    @api.model
    def _handle_tenant_menu_choice(self, session, body, tenant):
        """Interprète 1/2/3/0 dans le menu numéroté. Retourne None si pas un choix menu."""
        body_lower = (body or '').strip().lower()
        if body_lower in ('0', 'global', 'global menu', 'menu global'):
            session.cancel()
            session.clear_tenant()
            return [self._msg_text(self._global_menu_text())]
        if body_lower == '1' or self._wants_reservation(body_lower):
            session.cancel()
            session.write({'state': 'idle', 'tenant_code': tenant.code})
            session.set_tenant(tenant.code)
            result = session.start_booking()
            if result == 'otp_sent':
                return [self._msg_text(
                    f"*{tenant.name}* — code de vérification envoyé sur WhatsApp.\n"
                    "Répondez *CODE 123456* (remplacez par votre code).\n"
                    "Tapez *ANNULER* pour arrêter."
                )]
            return self._step_choose_salle(session)
        if body_lower == '2' or body_lower in ('salles', 'salle', 'rooms'):
            return [self._msg_text(self._salles_list_text(tenant))]
        if body_lower == '3':
            return [self._msg_text(self._tenant_numbered_menu_text(tenant))]
        if body_lower == '4' or body_lower in ('payer', 'paiement', 'pay'):
            return self._handle_pay_command(session, tenant, body)
        if body_lower in ('menu', 'aide', 'help'):
            return [self._msg_text(self._tenant_numbered_menu_text(tenant))]
        return None

    @api.model
    def _global_menu_text(self):
        tenants = self.env['sedana.whatsapp.tenant'].sudo().search([('active', '=', True)])
        lines = [
            '*SEDANA — Menu global*',
            '',
            'Choisissez un client en tapant *CODE MENU* :',
            '',
        ]
        for t in tenants:
            lines.append(f'• *{t.code} MENU* — {t.name}')
        lines.extend([
            '',
            'Exemple : *ROSSIGNOL MENU*',
            '',
            'Après confirmation, utilisez le menu numéroté (1 — Réserver, etc.).',
            'Tapez *GLOBAL MENU* pour revenir ici.',
        ])
        return '\n'.join(lines)

    @api.model
    def _tenant_required_text(self, in_flow=False):
        tenants = self.env['sedana.whatsapp.tenant'].sudo().search([('active', '=', True)])
        lines = [
            "*Identifiant établissement requis*",
            "",
            "Ce numéro WhatsApp dessert plusieurs clients.",
            "Préfixez chaque commande avec le code établissement :",
            "",
        ]
        for t in tenants:
            lines.append(f"• *{t.code} MENU* — {t.name}")
        lines.append("")
        lines.append("Exemple : *ROSSIGNOL MENU* puis *1* pour réserver")
        if in_flow:
            lines.append("")
            lines.append(
                "Votre session en cours a perdu l'identifiant. "
                "Relancez avec le préfixe (ex. *ROSSIGNOL RESERVER*)."
            )
        return '\n'.join(lines)

    @api.model
    def _unknown_command_text(self, tenant):
        if tenant:
            return (
                "Je n'ai pas compris.\n\n"
                + self._tenant_numbered_menu_text(tenant)
            )
        return (
            "Je n'ai pas compris.\n"
            "Tapez *ROSSIGNOL MENU* pour démarrer, ou *GLOBAL MENU*."
        )

    @api.model
    def _salle_image_url(self, salle_id):
        return f"{self._odoo_base_url().rstrip('/')}/api/v1/salles/{salle_id}/image"

    @api.model
    def _format_date_fr(self, d):
        return f"{JOURS_FR[d.weekday()]} {d.day} {MOIS_FR[d.month]}"

    @api.model
    def _format_price(self, amount):
        return f"{int(amount):,} FCFA".replace(',', ' ')

    @api.model
    def _menu_text(self, tenant=None):
        tenant = tenant or self.env['sedana.whatsapp.tenant'].browse()
        cfg = self._config(tenant)
        code = tenant.code if tenant else 'ROSSIGNOL'
        title = tenant.name if tenant else 'Assistant WhatsApp'
        return (
            f"*{title} — Assistant WhatsApp*\n\n"
            f"• *{code} RESERVER* — réserver pas à pas (salles, dates, paiement)\n"
            f"• *{code} SALLES* — liste des salles\n"
            "• *ANNULER* — annuler la réservation en cours\n"
            f"• *{code} AIDE* — ce menu\n\n"
            f"Site web : {cfg.get('booking_url', '')}"
        )

    @api.model
    def _salles_list_text(self, tenant=None):
        salles = self.env['rossignol.salle'].sudo().search([('active', '=', True)])
        code = tenant.code if tenant else 'ROSSIGNOL'
        if not salles:
            return "Aucune salle active."
        lines = ["*Salles disponibles :*"]
        for salle in salles:
            lines.append(
                f"• {salle.name} — {int(salle.capacite_min)}-{int(salle.capacite_max)} pers. "
                f"— {self._format_price(salle.tarif_horaire)}/h"
            )
        lines.append(f"\nTapez *{code} RESERVER* pour réserver.")
        return '\n'.join(lines)

    @api.model
    def _parse_choice(self, body, max_index):
        body = body.strip()
        if body.isdigit():
            idx = int(body)
            if 1 <= idx <= max_index:
                return idx
        return None

    @api.model
    def _parse_date_input(self, body):
        body = body.strip()
        for fmt in ('%d/%m/%Y', '%d/%m', '%d-%m-%Y', '%d-%m'):
            try:
                parsed = datetime.strptime(body, fmt).date()
                if fmt in ('%d/%m', '%d-%m'):
                    parsed = parsed.replace(year=date.today().year)
                return parsed
            except ValueError:
                continue
        return None

    @api.model
    def _load_pending(self, session):
        if not session.pending_choices:
            return {}
        try:
            return json.loads(session.pending_choices)
        except (json.JSONDecodeError, TypeError):
            return {}

    @api.model
    def _save_pending(self, session, data):
        session.write({'pending_choices': json.dumps(data, ensure_ascii=False)})

    # --- OTP ---

    @api.model
    def _handle_otp_code(self, session, body):
        parts = body.split(maxsplit=1)
        if len(parts) != 2:
            return [self._msg_text("Format : *CODE 123456*")]
        try:
            result = self.env['sedana.otp.verification'].verify_otp(session.phone, parts[1])
            session.store_otp_token(result['verification_token'])
            msgs = [self._msg_text("Code validé ! Choisissez votre salle :")]
            msgs.extend(self._step_choose_salle(session))
            return msgs
        except ValidationError:
            return [self._msg_text(
                "Code incorrect ou expiré. Demandez un nouveau code avec *RESERVER*."
            )]
        except Exception:
            _logger.exception('Vérification OTP WhatsApp échouée')
            return [self._msg_text(
                "Vérification impossible pour le moment. Réessayez plus tard."
            )]

    @api.model
    def _handle_awaiting_otp(self, session, body):
        if body.lower().startswith('code ') or body.lower().startswith('otp '):
            return self._handle_otp_code(session, body)
        return [self._msg_text(
            "En attente de votre code.\nRépondez *CODE 123456* ou tapez *ANNULER*."
        )]

    # --- Étapes ---

    @api.model
    def _step_choose_salle(self, session):
        salles = self.env['rossignol.salle'].sudo().search([('active', '=', True)], order='sequence, name')
        if not salles:
            return [self._msg_text("Aucune salle disponible pour le moment.")]

        self._save_pending(session, {
            'salles': [{'id': s.id, 'name': s.name} for s in salles],
        })
        session.write({'state': 'choose_salle'})

        messages = []
        lines = ["*Choisissez une salle (répondez par le numéro) :*\n"]
        for i, salle in enumerate(salles, 1):
            cap = f"{int(salle.capacite_min)}-{int(salle.capacite_max)} pers."
            price = self._format_price(salle.tarif_horaire)
            lines.append(f"{i}) {salle.name} — {cap} — {price}/h")
            if salle.image_principale:
                messages.append(self._msg_image(
                    self._salle_image_url(salle.id),
                    f"*{salle.name}*\n{cap} — {price}/h",
                ))
        lines.append("\n_Tapez le numéro (ex: 1) ou *ANNULER*_")
        messages.append(self._msg_text('\n'.join(lines)))
        return messages

    @api.model
    def _handle_choose_salle(self, session, body):
        pending = self._load_pending(session)
        salles = pending.get('salles', [])
        idx = self._parse_choice(body, len(salles))
        if not idx:
            return [self._msg_text("Numéro invalide. Choisissez une salle :")] + self._step_choose_salle(session)[-1:]

        salle_data = salles[idx - 1]
        salle = self.env['rossignol.salle'].sudo().browse(salle_data['id'])
        session.write({'salle_id': salle.id})
        return self._step_choose_date(session)

    @api.model
    def _step_choose_date(self, session):
        if not session.salle_id:
            return self._step_choose_salle(session)

        start = date.today() + timedelta(days=1)
        end = start + timedelta(days=14)
        data = WhatsAppCreneauxHelper.fetch_creneaux_data(
            self.env, session.salle_id.id, start, end, exclude_session_id=session.session_id
        )
        if not data:
            return [self._msg_text("Impossible de charger les disponibilités.")]

        available = WhatsAppCreneauxHelper.get_available_dates(
            data['horaires'], data['creneaux_occupes'], days=14, start=start
        )
        if not available:
            return [self._msg_text(
                f"Aucune date disponible pour *{session.salle_id.name}* dans les 14 prochains jours.\n"
                "Tapez *ANNULER* ou choisissez une autre salle avec *RESERVER*."
            )]

        self._save_pending(session, {'dates': [d.isoformat() for d in available]})
        session.write({
            'state': 'choose_date',
            'creneaux_snapshot': WhatsAppCreneauxHelper.snapshot_json(data),
        })

        lines = [f"*Dates disponibles — {session.salle_id.name} :*\n"]
        for i, d in enumerate(available[:10], 1):
            lines.append(f"{i}) {self._format_date_fr(d)}")
        if len(available) > 10:
            lines.append(f"... et {len(available) - 10} autres (tapez JJ/MM/AAAA)")
        lines.append("\n_Répondez par le numéro ou une date (JJ/MM)_")
        return [self._msg_text('\n'.join(lines))]

    @api.model
    def _handle_choose_date(self, session, body):
        pending = self._load_pending(session)
        dates_iso = pending.get('dates', [])
        chosen = None

        idx = self._parse_choice(body, len(dates_iso))
        if idx:
            chosen = date.fromisoformat(dates_iso[idx - 1])
        else:
            parsed = self._parse_date_input(body)
            if parsed and parsed.isoformat() in dates_iso:
                chosen = parsed

        if not chosen:
            return [self._msg_text("Date invalide.")] + self._step_choose_date(session)

        session.write({'date_reservation': chosen})
        return self._step_choose_time(session)

    @api.model
    def _step_choose_time(self, session):
        data = self._creneaux_for_session(session)
        if not data:
            return [self._msg_text("Erreur chargement créneaux.")]

        hours = WhatsAppCreneauxHelper.get_available_hours(
            session.date_reservation, data['horaires'], data['creneaux_occupes']
        )
        if not hours:
            session.write({'state': 'choose_date'})
            return [self._msg_text(
                "Plus d'horaires ce jour-là (mise à jour temps réel).\nChoisissez une autre date :"
            )] + self._step_choose_date(session)

        self._save_pending(session, {'hours': hours})
        session.write({'state': 'choose_time'})

        lines = [f"*Heures disponibles — {self._format_date_fr(session.date_reservation)} :*\n"]
        for i, h in enumerate(hours[:12], 1):
            lines.append(f"{i}) {h}")
        lines.append("\n_Répondez par le numéro_")
        return [self._msg_text('\n'.join(lines))]

    @api.model
    def _handle_choose_time(self, session, body):
        pending = self._load_pending(session)
        hours = pending.get('hours', [])
        idx = self._parse_choice(body, len(hours))
        if not idx:
            return [self._msg_text("Heure invalide.")] + self._step_choose_time(session)

        session.write({'heure_debut': hours[idx - 1]})
        return self._step_choose_duration(session)

    @api.model
    def _step_choose_duration(self, session):
        data = self._creneaux_for_session(session)
        if not data:
            return [self._msg_text("Erreur chargement créneaux.")]

        durees = WhatsAppCreneauxHelper.get_available_durations(
            session.date_reservation,
            session.heure_debut,
            data['horaires'],
            data['creneaux_occupes'],
        )
        if not durees:
            session.write({'heure_debut': False, 'state': 'choose_time'})
            return [self._msg_text(
                "Cette heure n'est plus disponible.\nChoisissez une autre heure :"
            )] + self._step_choose_time(session)

        tarif = session.salle_id.tarif_horaire
        self._save_pending(session, {'durees': durees})
        session.write({'state': 'choose_duration'})

        lines = ["*Durée de la session :*\n"]
        for i, d in enumerate(durees, 1):
            montant = int(d * tarif)
            lines.append(f"{i}) {d}h — {self._format_price(montant)}")
        lines.append("\n_Répondez par le numéro_")
        return [self._msg_text('\n'.join(lines))]

    @api.model
    def _handle_choose_duration(self, session, body):
        pending = self._load_pending(session)
        durees = pending.get('durees', [])
        idx = self._parse_choice(body, len(durees))
        if not idx:
            return [self._msg_text("Durée invalide.")] + self._step_choose_duration(session)

        duree = int(durees[idx - 1])
        date_debut = WhatsAppCreneauxHelper.time_str_to_datetime(session.date_reservation, session.heure_debut)
        date_fin = date_debut + timedelta(hours=duree)
        montant = duree * session.salle_id.tarif_horaire

        session.write({
            'duree_heures': duree,
            'date_debut': date_debut,
            'date_fin': date_fin,
            'montant_total': montant,
        })
        return self._step_choose_persons(session)

    @api.model
    def _step_choose_persons(self, session):
        salle = session.salle_id
        session.write({'state': 'choose_persons'})
        return [self._msg_text(
            f"*Nombre de personnes ?*\n"
            f"Capacité : {int(salle.capacite_min)} à {int(salle.capacite_max)} personnes\n\n"
            f"Répondez par un nombre (ex: {int(salle.capacite_min)})"
        )]

    @api.model
    def _handle_choose_persons(self, session, body):
        if not body.isdigit():
            return [self._msg_text("Entrez un nombre valide.")] + self._step_choose_persons(session)

        nb = int(body)
        salle = session.salle_id
        if nb < salle.capacite_min or nb > salle.capacite_max:
            return [self._msg_text(
                f"La salle accepte {int(salle.capacite_min)} à {int(salle.capacite_max)} personnes."
            )] + self._step_choose_persons(session)

        session.write({'nb_personnes': nb, 'state': 'choose_name'})
        return [self._msg_text("Quel est votre *prénom* ?")]

    @api.model
    def _handle_choose_name(self, session, body):
        prenom = body.strip()
        if len(prenom) < 2 or not re.match(r'^[\w\s\-àâäéèêëïîôùûüçÀÂÄÉÈÊËÏÎÔÙÛÜÇ]+$', prenom, re.UNICODE):
            return [self._msg_text("Prénom invalide. Réessayez :")]

        session.write({'client_prenoms': prenom, 'state': 'recap'})
        return self._step_recap(session)

    @api.model
    def _step_recap(self, session):
        salle = session.salle_id
        debut = session.date_debut.strftime('%d/%m/%Y %H:%M')
        fin = session.date_fin.strftime('%H:%M')
        return [self._msg_text(
            f"*Récapitulatif de votre réservation*\n\n"
            f"Salle : *{salle.name}*\n"
            f"Date : {debut} → {fin}\n"
            f"Personnes : {session.nb_personnes}\n"
            f"Total : *{self._format_price(session.montant_total)}*\n\n"
            f"Répondez *OUI* pour enregistrer la réservation\n"
            f"ou *ANNULER* pour abandonner.\n\n"
            f"_Vous recevrez une référence, puis pourrez payer quand vous voulez._"
        )]

    @api.model
    def _handle_recap(self, session, body):
        if body.lower() not in ('oui', 'yes', 'ok', 'confirmer', 'valider'):
            return [self._msg_text("Répondez *OUI* pour confirmer ou *ANNULER*.")] + self._step_recap(session)

        data = self._creneaux_for_session(session)
        if data and not WhatsAppCreneauxHelper.is_slot_free(
            session.date_reservation,
            session.heure_debut,
            session.duree_heures,
            data['creneaux_occupes'],
            data['horaires'],
        ):
            session.write({'state': 'choose_date', 'heure_debut': False, 'duree_heures': 0})
            return [
                self._msg_text("Ce créneau vient d'être pris. Choisissez une nouvelle date :"),
                *self._step_choose_date(session),
            ]

        ok, message = CreneauxHold.acquire(
            self.env,
            session.salle_id.id,
            session.session_id,
            session.date_debut,
            session.date_fin,
        )
        if not ok:
            session.write({'state': 'choose_date', 'heure_debut': False, 'duree_heures': 0})
            return [
                self._msg_text(f"{message}\nChoisissez une autre date :"),
                *self._step_choose_date(session),
            ]

        try:
            reservation = self._create_reservation(session)
        except ValidationError:
            CreneauxHold.release(session.salle_id.id, session.session_id)
            return [self._msg_text(
                "Réservation impossible pour ce créneau. Tapez *1* pour recommencer."
            )]
        except Exception:
            CreneauxHold.release(session.salle_id.id, session.session_id)
            _logger.exception('Création réservation WA échouée')
            return [self._msg_text(
                "Une erreur est survenue. Tapez *1* pour recommencer."
            )]

        CreneauxHold.release(session.salle_id.id, session.session_id)
        tenant = session.get_tenant()
        session.write({
            'state': 'awaiting_payment',
            'reservation_id': reservation.id,
            'payment_id': False,
        })

        return [
            self._msg_text(
                f"*Réservation enregistrée !*\n\n"
                f"{self._format_reservation_summary(reservation)}\n\n"
                f"📌 Conservez cette référence : *{reservation.reference}*\n\n"
                "Pour payer *maintenant*, tapez *PAYER*\n"
                f"Pour payer *plus tard*, revenez sur WhatsApp avec :\n"
                f"*PAYER {reservation.reference}*\n\n"
                "Le créneau sera revérifié au moment du paiement.\n"
                "*ANNULER* — abandonner cette réservation."
            ),
        ]

    @api.model
    def _handle_payment_pending(self, session, body):
        tenant = session.get_tenant()
        if session.payment_id and session.payment_id.state == 'paid':
            return [self._msg_text(
                f"Paiement déjà reçu ! Réf. *{session.reservation_id.reference}* confirmée."
            )]
        if body_lower := (body or '').strip().lower():
            if body_lower in ('annuler', 'cancel'):
                return self._handle_awaiting_payment(session, body)
            if self._wants_pay(body_lower) or body_lower == 'lien':
                return self._send_payment_link(session, session.reservation_id, tenant)

        payment = session.payment_id
        if payment and payment.state == 'expired':
            return self._send_payment_link(session, session.reservation_id, tenant)

        payment_url = (
            self._payment_url(payment.reference, tenant=tenant)
            if payment and payment.state == 'pending' else ''
        )
        ref = session.reservation_id.reference if session.reservation_id else '—'
        return [self._msg_text(
            f"Paiement en attente — *{ref}*\n\n"
            f"Finalisez ici :\n{payment_url}\n\n"
            f"Lien expiré ? Tapez *PAYER* ou *PAYER {ref}*\n"
            "*ANNULER* — abandonner la réservation."
        )]

    @api.model
    def _creneaux_for_session(self, session):
        if not session.salle_id or not session.date_reservation:
            return None
        start = session.date_reservation
        end = start + timedelta(days=1)
        return WhatsAppCreneauxHelper.fetch_creneaux_data(
            self.env, session.salle_id.id, start, end, exclude_session_id=session.session_id
        )

    @api.model
    def _create_reservation(self, session):
        Client = self.env['rossignol.client'].sudo()
        phone_digits = re.sub(r'\D', '', session.phone)
        email = f"wa.{phone_digits}@rossignol.booking"

        client = Client.find_or_create({
            'nom': '',
            'prenoms': session.client_prenoms or 'Client',
            'email': email,
            'telephone': session.phone,
        })

        Reservation = self.env['rossignol.reservation'].sudo()
        return Reservation.create({
            'salle_id': session.salle_id.id,
            'client_id': client.id,
            'date_debut': session.date_debut,
            'date_fin': session.date_fin,
            'nb_personnes': session.nb_personnes,
            'state': 'pending',
        })