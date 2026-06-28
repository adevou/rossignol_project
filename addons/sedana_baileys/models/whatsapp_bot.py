# -*- coding: utf-8 -*-
import json
import logging
import re
import urllib.parse
from datetime import datetime, timedelta, date

from odoo import api, fields, models
from odoo.exceptions import ValidationError

from odoo.addons.rossignol_booking.models.creneaux_hold import CreneauxHold
from .wa_i18n import normalize_lang, t
from .whatsapp_creneaux import WhatsAppCreneauxHelper, DUREES_HEURES

_logger = logging.getLogger(__name__)

JOURS_FR = ['Lun', 'Mar', 'Mer', 'Jeu', 'Ven', 'Sam', 'Dim']
MOIS_FR = [
    '', 'janv.', 'févr.', 'mars', 'avr.', 'mai', 'juin',
    'juil.', 'août', 'sept.', 'nov.', 'déc.',
]
BOOKING_FLOW_STATES = (
    'awaiting_otp', 'choose_salle', 'choose_date', 'choose_time',
    'choose_duration', 'choose_persons', 'choose_name', 'recap',
)


class WhatsAppBot(models.AbstractModel):
    _name = 'sedana.whatsapp.bot'
    _description = 'Bot WhatsApp Rossignol Booking'

    @api.model
    def _lang(self, session):
        return session.effective_lang() if session else normalize_lang(None)

    @api.model
    def handle_incoming(self, phone, text, jid=None, channel=None):
        """Entrée locale (Baileys) - client Rossignol uniquement."""
        Session = self.env['sedana.whatsapp.session'].sudo()
        Client = self.env['sedana.whatsapp.client'].sudo()
        normalized = Session.normalize_phone(phone) if phone else False
        session = Session.get_or_create(normalized, jid=jid, channel=channel)
        client = session.get_client()
        if not client:
            client = Client.get_local()
            if client:
                session.set_client(client.code)
        return self.handle_client_incoming(
            phone, text, client=client, session=session, jid=jid, channel=channel,
        )

    @api.model
    def handle_client_location(self, phone, latitude, longitude, client=None, tenant=None,
                               session=None, jid=None, channel=None, name='', address='',
                               hub_consent_accepted=None, lang=None):
        """Position partagée par l'utilisateur (réponse location request 360dialog)."""
        Gate = self.env['sedana.whatsapp.consent.gate'].sudo()
        gate_result = Gate.handle_inbound(
            phone, '', session=session, channel=channel,
            hub_consent_accepted=hub_consent_accepted, lang=lang,
        )
        consent_msgs = Gate.unwrap_result(gate_result)
        if consent_msgs is not None:
            return consent_msgs

        client = client or tenant
        normalized = self.env['sedana.otp.verification'].normalize_phone(phone) if phone else False
        Session = self.env['sedana.whatsapp.session'].sudo()
        if not session:
            session = Session.get_or_create(normalized, jid=jid, channel=channel)
        if client and client.code:
            session.set_client(client.code)
        else:
            client = session.get_client()
        if not client:
            return [self._msg_text(self._tenant_required_text())]
        if session.state != 'awaiting_user_location':
            lang = self._lang(session)
            # GPS partagé explicitement : traiter même si l'état a été désynchronisé
            # (ex. erreur hub webhook, session repassée en tenant_menu).
            if session.state in ('tenant_menu', 'idle', 'completed'):
                return self._handle_user_location_shared(
                    session, client, latitude, longitude, name=name, address=address,
                )
            return [self._msg_text(self._unknown_command_text(client, lang=lang))]
        return self._handle_user_location_shared(
            session, client, latitude, longitude, name=name, address=address,
        )

    @api.model
    def handle_client_incoming(self, phone, text, client=None, tenant=None, session=None,
                                 jid=None, channel=None, hub_consent_accepted=None, lang=None):
        """Logique métier client Rossignol (catalogue multi-client = wa-hub-sedana)."""
        Gate = self.env['sedana.whatsapp.consent.gate'].sudo()
        gate_result = Gate.handle_inbound(
            phone, text, session=session, channel=channel,
            hub_consent_accepted=hub_consent_accepted, lang=lang,
        )
        consent_msgs = Gate.unwrap_result(gate_result)
        if consent_msgs is not None:
            return consent_msgs

        client = client or tenant
        normalized = self.env['sedana.otp.verification'].normalize_phone(phone) if phone else False
        Session = self.env['sedana.whatsapp.session'].sudo()
        if not session:
            session = Session.get_or_create(normalized, jid=jid, channel=channel)
        if client and client.code:
            session.set_client(client.code)
        else:
            client = session.get_client()

        body = (text or '').strip()
        if not body:
            return []
        body_lower = body.lower()
        lang = self._lang(session)

        if session.state == 'awaiting_user_location':
            if body_lower in ('annuler', 'cancel', 'stop', 'quit', 'menu'):
                session.write({'state': 'tenant_menu'})
                return [self._msg_text(
                    t('venue_location_cancelled', lang)
                    + self._tenant_numbered_menu_text(client, lang=lang)
                )]
            return [self._msg_text(t('venue_location_pending', lang))]
        hub_idle = Session._hub_idle_states()
        in_flow = session.state not in hub_idle
        menu_triggers = frozenset({
            'menu', 'demarrer', 'démarrer', 'start', 'commencer', 'aide', 'help',
        })

        if body_lower in menu_triggers:
            if client:
                if session.state not in hub_idle and session.state != 'tenant_intro':
                    return [self._msg_text(self._session_status_text(session, client))]
                if session.state in ('idle', 'completed'):
                    return self.enter_tenant_session(session, client)
                if session.state == 'tenant_intro':
                    session.write({'state': 'tenant_menu'})
                return [self._msg_text(self._tenant_numbered_menu_text(client, lang=lang))]
            return [self._msg_text(self._global_menu_text(lang=lang))]

        if session.state == 'tenant_intro':
            return self._handle_tenant_intro(session, body, client)

        if session.state == 'tenant_menu':
            routed = self._handle_tenant_menu_choice(session, body, client)
            if routed is not None:
                return routed

        if session.state not in BOOKING_FLOW_STATES:
            if self._wants_pay(body_lower) or self._parse_reservation_ref(body):
                return self._handle_pay_command(session, client, body)

        if body_lower in ('bonjour', 'salut', 'hi', 'hello'):
            if client and session.state in ('tenant_menu', 'idle', 'completed'):
                return [self._msg_text(self._tenant_numbered_menu_text(client, lang=lang))]
            return [self._msg_text(self._menu_text(client))]

        if body_lower in ('annuler', 'cancel', 'stop', 'quit'):
            session.cancel()
            if client:
                session.write({'state': 'tenant_menu'})
                return [self._msg_text(
                    t('cancel_ok', lang) + self._tenant_numbered_menu_text(client, lang=lang)
                )]
            return [self._msg_text(self._tenant_required_text(lang=lang))]

        if (
            client
            and session.state in ('idle', 'completed')
            and session.state not in BOOKING_FLOW_STATES
            and not in_flow
        ):
            choice = self._handle_tenant_menu_choice(session, body, client)
            if choice is not None:
                return choice

        if not client and not in_flow:
            return [self._msg_text(self._tenant_required_text(lang=lang))]

        if not client:
            return [self._msg_text(self._tenant_required_text(in_flow=True, lang=lang))]

        if self._wants_reservation(body_lower) and session.state not in ('tenant_intro',):
            session.cancel()
            session = Session.get_or_create(normalized, jid=jid, channel=channel)
            session.set_client(client.code)
            result = session.start_booking()
            if result == 'otp_sent':
                return []
            return self._step_choose_salle(session)

        if body_lower.startswith('code ') or body_lower.startswith('otp '):
            return self._handle_otp_code(session, body)

        sync = session.refresh_creneaux()
        if sync == 'slot_lost':
            return [
                self._msg_text(t('slot_lost', self._lang(session))),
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
            'follow_reservation': lambda s, b: self._handle_follow_reservation_choice(
                s, b, client,
            ),
        }
        if body_lower in ('salles', 'salle', 'rooms'):
            return self._salles_list_messages(client)

        handler = handlers.get(session.state)
        if handler:
            return handler(session, body)

        return [self._msg_text(self._unknown_command_text(client, lang=lang))]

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
        """Hors menu numéroté uniquement - *4* est réservé aux choix de réservation."""
        return body_lower in ('payer', 'paiement', 'pay') or body_lower.startswith('payer ')

    @api.model
    def _wants_follow_reservation(self, body_lower):
        if body_lower in (
            '3', 'suivre', 'statut', 'suivi',
            'ma reservation', 'ma réservation', 'mes reservations', 'mes réservations',
            'suivre ma reservation', 'suivre ma réservation', 'suivre reservation',
        ):
            return True
        return bool(re.search(
            r'\b(suivre|statut)\b.*\b(r[eé]servation|resa)\b',
            body_lower,
        ))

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
    def _reservation_status_label(self, reservation):
        labels = {
            'pending': 'En attente de paiement',
            'confirmed': 'Confirmée',
            'done': 'Terminée',
            'cancelled': 'Annulée',
            'draft': 'Brouillon',
        }
        return labels.get(reservation.state, reservation.state)

    @api.model
    def _find_reservations_for_phone(self, session, limit=5):
        Reservation = self.env['rossignol.reservation'].sudo()
        phone_suffix = self._normalize_phone_digits(session.phone)[-8:]
        if not phone_suffix or len(phone_suffix) < 8:
            return Reservation.browse()
        clients = self.env['rossignol.client'].sudo().search([
            '|', '|',
            ('telephone', 'ilike', phone_suffix),
            ('telephone', 'ilike', f'228{phone_suffix}'),
            ('telephone', 'ilike', f'+228{phone_suffix}'),
        ])
        if not clients:
            candidates = Reservation.search([
                ('state', 'not in', ['cancelled', 'draft']),
            ], order='date_debut desc', limit=100)
            return candidates.filtered(
                lambda r: self._reservation_belongs_to_phone(r, session.phone),
            )[:limit]
        return Reservation.search([
            ('client_id', 'in', clients.ids),
            ('state', 'not in', ['cancelled', 'draft']),
        ], order='date_debut desc', limit=limit)

    @api.model
    def _show_reservation_follow_up(self, session, reservation, tenant):
        summary = self._format_reservation_summary(reservation)
        status = self._reservation_status_label(reservation)
        if reservation.state == 'pending':
            return self._send_payment_link(session, reservation, tenant)
        if reservation.state == 'confirmed':
            return [self._msg_text(
                f"*Suivi réservation*\n\n{summary}\n\n"
                f"Statut : *{status}* ✅\n"
                "Votre créneau est bien réservé. À bientôt !"
            )]
        if reservation.state == 'done':
            return [self._msg_text(
                f"*Suivi réservation*\n\n{summary}\n\n"
                f"Statut : *{status}*\n"
                "Merci d'avoir choisi Rossignol Karaoké."
            )]
        return [self._msg_text(
            f"*Suivi réservation*\n\n{summary}\n\nStatut : *{status}*"
        )]

    @api.model
    def _handle_follow_reservation(self, session, tenant, body):
        ref = self._parse_reservation_ref(body)
        if ref:
            Reservation = self.env['rossignol.reservation'].sudo()
            reservation = Reservation.search([('reference', '=', ref)], limit=1)
            if not reservation:
                return [self._msg_text(f"Réservation *{ref}* introuvable.")]
            if not self._reservation_belongs_to_phone(reservation, session.phone):
                return [self._msg_text(
                    "Cette réservation n'est pas associée à votre numéro."
                )]
            session.write({'state': 'tenant_menu'})
            return self._show_reservation_follow_up(session, reservation, tenant)

        reservations = self._find_reservations_for_phone(session)
        if not reservations:
            return [self._msg_text(
                "Aucune réservation trouvée pour votre numéro.\n\n"
                "Tapez *1* pour réserver une salle."
            )]

        if len(reservations) == 1:
            session.write({'state': 'tenant_menu'})
            return self._show_reservation_follow_up(session, reservations[0], tenant)

        lines = ["*Vos réservations récentes*", ""]
        for idx, res in enumerate(reservations, start=1):
            debut = res.date_debut.strftime('%d/%m/%Y %H:%M')
            lines.append(
                f"{self._choice_line(idx, res.reference)}\n"
                f"   {res.salle_id.name} - {debut}\n"
                f"   Statut : {self._reservation_status_label(res)}"
            )
        lines.extend([
            "",
            "Répondez avec le *numéro* (ex. *1*) ou la référence *RES/…*",
            "Tapez *MENU* pour revenir.",
        ])
        self._save_pending(session, {
            'reservation_ids': reservations.ids,
        })
        session.write({'state': 'follow_reservation'})
        return [self._msg_text('\n'.join(lines))]

    @api.model
    def _handle_follow_reservation_choice(self, session, body, tenant):
        body_lower = (body or '').strip().lower()
        if body_lower in ('annuler', 'cancel', 'menu', 'aide', 'help'):
            session.write({'state': 'tenant_menu', 'pending_choices': False})
            return [self._msg_text(self._tenant_numbered_menu_text(tenant))]

        ref = self._parse_reservation_ref(body)
        if ref:
            Reservation = self.env['rossignol.reservation'].sudo()
            reservation = Reservation.search([('reference', '=', ref)], limit=1)
            if reservation and self._reservation_belongs_to_phone(reservation, session.phone):
                session.write({'state': 'tenant_menu', 'pending_choices': False})
                return self._show_reservation_follow_up(session, reservation, tenant)

        pending = self._load_pending(session)
        res_ids = pending.get('reservation_ids', [])
        if body_lower.isdigit():
            idx = int(body_lower) - 1
            if 0 <= idx < len(res_ids):
                reservation = self.env['rossignol.reservation'].sudo().browse(res_ids[idx])
                session.write({'state': 'tenant_menu', 'pending_choices': False})
                return self._show_reservation_follow_up(session, reservation, tenant)

        return [self._msg_text(
            "Choix invalide. Répondez avec le *numéro* ou *RES/2026/00001*.\n"
            "Tapez *MENU* pour revenir."
        )]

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
            "Ou tapez *PAYER* si vous venez de terminer une réservation."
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
        checkout_url = self._resolve_payment_checkout_url(payment.reference, tenant=tenant)
        session.write({
            'state': 'payment_pending',
            'reservation_id': reservation.id,
            'payment_id': payment.id,
        })
        return [self._msg_payment_link_cta(reservation, payment, checkout_url)]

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
        if body_lower in ('annuler', 'cancel') or body_lower == '2':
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
        if self._wants_pay(body_lower) or body_lower in ('oui', 'ok', 'yes', '1'):
            return self._send_payment_link(session, session.reservation_id, tenant)
        ref = session.reservation_id.reference if session.reservation_id else '-'
        return [self._msg_text(
            f"Réservation *{ref}* en attente de paiement.\n\n"
            f"{self._format_reservation_summary(session.reservation_id)}\n\n"
            f"{self._choice_line(1, 'PAYER maintenant (créneau revérifié)')}\n"
            f"{self._choice_line(2, 'ANNULER')}\n\n"
            f"Ou *PAYER {ref}* plus tard depuis WhatsApp."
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

    CHOICE_SEP = ' -- '

    @api.model
    def _choice_line(self, key, label):
        """Choix numéroté unifié : *1* -- Libellé (gras sur la touche à taper)."""
        return f"*{key}*{self.CHOICE_SEP}{label}"

    @api.model
    def _msg_text(self, text):
        return {'type': 'text', 'text': text}

    @api.model
    def _msg_interactive_buttons(self, body, buttons):
        return {
            'type': 'interactive_buttons',
            'body': body,
            'buttons': (buttons or [])[:3],
        }

    @api.model
    def _msg_interactive_cta_url(self, body, display_text, url):
        return {
            'type': 'interactive_cta_url',
            'body': body,
            'display_text': (display_text or 'Ouvrir')[:20],
            'url': url,
        }

    @api.model
    def _msg_interactive_media_carousel(self, body, cards):
        return {
            'type': 'interactive_media_carousel',
            'body': body,
            'cards': cards or [],
        }

    @api.model
    def _msg_location_request(self, body):
        return {
            'type': 'interactive_location_request',
            'body': body,
        }

    @api.model
    def _supports_location_request(self):
        provider = self.env['sedana.baileys.client'].get_whatsapp_provider()
        return provider in ('cloud_360', 'wa_hub')

    @api.model
    def _msg_location(self, latitude, longitude, name='', address=''):
        return {
            'type': 'location',
            'latitude': latitude,
            'longitude': longitude,
            'name': name or '',
            'address': address or '',
        }

    @api.model
    def _venue_location_config(self, tenant=None):
        tenant = tenant or self.env['sedana.whatsapp.client'].get_local()
        if not tenant:
            return {}
        return {
            'latitude': tenant.venue_latitude,
            'longitude': tenant.venue_longitude,
            'name': tenant.name or 'Rossignol Karaoké',
            'address': tenant.venue_address or 'Lomé, Togo',
            'maps_url': tenant.venue_maps_url or '',
        }

    @api.model
    def _plus_vtc_config(self):
        cfg = self.env['sedana.baileys.client']._config()
        phone = (cfg.get('plus_vtc_whatsapp') or '').strip()
        return {
            'subscribed': bool(cfg.get('plus_vtc_subscribed')) and bool(phone),
            'whatsapp': phone,
            'provider': (cfg.get('plus_vtc_provider') or 'WWVTC').strip(),
        }

    @api.model
    def _normalize_wa_phone(self, phone):
        digits = re.sub(r'\D', '', phone or '')
        if digits.startswith('00'):
            digits = digits[2:]
        return digits

    @api.model
    def _build_wa_me_url(self, phone, text=''):
        digits = self._normalize_wa_phone(phone)
        if not digits:
            return ''
        base = f'https://wa.me/{digits}'
        if text:
            return f'{base}?text={urllib.parse.quote(text)}'
        return base

    @api.model
    def _venue_maps_url(self, cfg, origin_lat=None, origin_lng=None):
        dest_lat, dest_lng = cfg.get('latitude'), cfg.get('longitude')
        if not dest_lat or not dest_lng:
            return cfg.get('maps_url') or ''
        if origin_lat is not None and origin_lng is not None:
            return (
                'https://www.google.com/maps/dir/?api=1'
                f'&origin={origin_lat},{origin_lng}'
                f'&destination={dest_lat},{dest_lng}'
            )
        return (
            cfg.get('maps_url')
            or f'https://www.google.com/maps/dir/?api=1&destination={dest_lat},{dest_lng}'
        )

    @api.model
    def _venue_vtc_wa_url(self, cfg, lang, origin_lat=None, origin_lng=None, origin_label=''):
        vtc = self._plus_vtc_config()
        if not vtc.get('subscribed'):
            return ''
        origin_line = ''
        if origin_label:
            origin_line = (
                f'\n📌 Départ : {origin_label}' if lang == 'fr'
                else f'\n📌 Pickup: {origin_label}'
            )
        elif origin_lat is not None and origin_lng is not None:
            origin_line = (
                f'\n📌 Départ : {origin_lat},{origin_lng}' if lang == 'fr'
                else f'\n📌 Pickup: {origin_lat},{origin_lng}'
            )
        text = t(
            'venue_vtc_prefill', lang,
            destination=cfg.get('name') or 'Rossignol',
            address=cfg.get('address') or '',
            origin_line=origin_line,
        )
        return self._build_wa_me_url(vtc['whatsapp'], text)

    @api.model
    def _venue_navigation_messages(self, cfg, lang, origin_lat=None, origin_lng=None,
                                   origin_label=''):
        """Google Maps + VTC WWVTC (SEDANA PLUS) après durée / carte Rossignol."""
        messages = []
        maps_url = self._venue_maps_url(cfg, origin_lat, origin_lng)
        if maps_url:
            messages.append(self._msg_interactive_cta_url(
                t('venue_maps_section_body', lang),
                t('venue_maps_cta_label', lang),
                maps_url,
            ))
        vtc_url = self._venue_vtc_wa_url(
            cfg, lang, origin_lat=origin_lat, origin_lng=origin_lng, origin_label=origin_label,
        )
        if vtc_url:
            messages.append(self._msg_interactive_cta_url(
                t('venue_vtc_section_body', lang),
                t('venue_vtc_cta_label', lang),
                vtc_url,
            ))
        return messages

    @api.model
    def _wants_venue_location(self, body_lower):
        return body_lower in (
            '4', 'venir', 'adresse', 'localisation', 'location', 'maps',
            'plan', 'itinéraire', 'itineraire', 'directions', 'gps',
        )

    @api.model
    def _venue_location_request_messages(self, tenant=None, lang=None, session=None):
        """Option 4 - demande la position utilisateur puis calcule le trajet."""
        lang = normalize_lang(lang)
        cfg = self._venue_location_config(tenant)
        if not cfg.get('latitude') or not cfg.get('longitude'):
            return [self._msg_text(t('venue_location_unavailable', lang))]

        if self._supports_location_request():
            if session:
                session.write({'state': 'awaiting_user_location'})
            return [self._msg_location_request(t('venue_location_request_body', lang, name=cfg['name']))]

        return self._venue_location_messages(tenant, lang=lang)

    @api.model
    def _handle_user_location_shared(self, session, tenant, latitude, longitude,
                                     name='', address=''):
        lang = self._lang(session)
        cfg = self._venue_location_config(tenant)
        dest_lat, dest_lng = cfg.get('latitude'), cfg.get('longitude')
        if not dest_lat or not dest_lng:
            session.write({'state': 'tenant_menu'})
            return [self._msg_text(t('venue_location_unavailable', lang))]

        Travel = self.env['sedana.whatsapp.travel'].sudo()
        seconds = Travel.driving_duration_seconds(latitude, longitude, dest_lat, dest_lng)
        duration_text = Travel.format_duration(seconds, lang) if seconds else ''

        session.write({'state': 'tenant_menu'})
        messages = []
        origin_label = (name or address or '').strip()
        address_line = f'\n📫 {cfg["address"]}' if cfg.get('address') else ''
        if duration_text:
            origin_line = ''
            if origin_label:
                origin_line = (
                    f'\n📌 Départ : {origin_label}' if lang == 'fr'
                    else f'\n📌 From: {origin_label}'
                )
            messages.append(self._msg_text(t(
                'venue_travel_summary', lang,
                duration=duration_text,
                destination=cfg['name'],
                address_line=address_line,
                origin_line=origin_line,
            )))
        else:
            messages.append(self._msg_text(t(
                'venue_travel_no_duration', lang,
                destination=cfg['name'],
                address=cfg.get('address') or cfg['name'],
            )))

        messages.append(self._msg_location(
            dest_lat,
            dest_lng,
            name=cfg['name'],
            address=cfg.get('address') or cfg['name'],
        ))
        messages.extend(self._venue_navigation_messages(
            cfg, lang,
            origin_lat=latitude,
            origin_lng=longitude,
            origin_label=origin_label,
        ))
        return messages

    @api.model
    def _venue_location_messages(self, tenant=None, lang=None):
        """Fallback - pin établissement sans demande de position."""
        lang = normalize_lang(lang)
        cfg = self._venue_location_config(tenant)
        if not cfg.get('latitude') or not cfg.get('longitude'):
            return [self._msg_text(t('venue_location_unavailable', lang))]
        intro = t('venue_location_pin_intro', lang, name=cfg['name'], address=cfg['address'])
        messages = [
            self._msg_text(intro),
            self._msg_location(
                cfg['latitude'],
                cfg['longitude'],
                name=cfg['name'],
                address=cfg['address'],
            ),
        ]
        messages.extend(self._venue_navigation_messages(cfg, lang))
        return messages

    @api.model
    def _otp_sent_hint_text(self, tenant_name):
        plus = self.env['sedana.otp.verification'].is_plus_otp_subscribed()
        header = '✨ *SEDANA PLUS* - vérification sécurisée\n\n' if plus else ''
        return (
            f"{header}"
            f"*{tenant_name}* - code envoyé.\n\n"
            "👉 Touchez le *lien* dans le message pour saisir votre code "
            "(fenêtre web intégrée WhatsApp).\n\n"
            "Secours : répondez *CODE 123456* avec votre code.\n"
            "Tapez *ANNULER* pour arrêter."
        )

    @api.model
    def deliver_messages(self, session, messages):
        if not session or not messages:
            return False
        return self.env['sedana.whatsapp.outbound'].send_messages(
            session.phone,
            messages,
            jid=session.whatsapp_jid,
            channel=session.message_channel,
        )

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
    def _resolve_payment_checkout_url(self, payment_ref, tenant=None):
        """URL checkout - client direct ou page hub /wa/payment selon config PLUS."""
        cfg = self._config(tenant)
        code = (tenant.code if tenant else cfg.get('hub_tenant_code') or 'ROSSIGNOL').strip().upper()
        if cfg.get('plus_payment_managed_by_hub'):
            base = (
                cfg.get('plus_payment_web_url')
                or cfg.get('hub_api_url')
                or 'https://wa-api.sedana.cc'
            ).rstrip('/')
            return f'{base}/wa/payment?ref={payment_ref}&tenant={code}'
        return self._payment_url(payment_ref, tenant=tenant)

    @api.model
    def _payment_registered_body(self, reservation, payment):
        return (
            f"*Réservation enregistrée !*\n\n"
            f"{self._format_reservation_summary(reservation)}\n\n"
            f"📌 Conservez cette référence : *{reservation.reference}*\n\n"
            f"{self._choice_line(1, f'PAYER maintenant ({self._format_price(payment.amount)})')}\n"
            f"{self._choice_line(2, 'ANNULER')}\n\n"
            f"Le créneau sera revérifié au moment du paiement.\n"
            f"_Lien valide 30 minutes._"
        )

    @api.model
    def _msg_payment_cta(self, reservation, payment, checkout_url):
        return self._msg_interactive_cta_url(
            self._payment_registered_body(reservation, payment),
            'Payer maintenant',
            checkout_url,
        )

    @api.model
    def _msg_payment_link_cta(self, reservation, payment, checkout_url):
        body = (
            f"*Paiement - {reservation.reference}*\n\n"
            f"{self._format_reservation_summary(reservation)}\n\n"
            f"Créneau vérifié - toujours disponible.\n\n"
            f"Montant : *{self._format_price(payment.amount)}*\n\n"
            f"{self._choice_line(1, 'PAYER maintenant')}\n"
            f"{self._choice_line(2, 'ANNULER')}"
        )
        return self._msg_interactive_cta_url(body, 'Payer maintenant', checkout_url)

    @api.model
    def try_rossignol_entry(self, session, body, body_lower):
        """Raccourcis depuis la page réservation (RESERVER, MENU sans préfixe)."""
        tenant = self.env['sedana.whatsapp.client'].get_by_code('ROSSIGNOL')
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
        """ROSSIGNOL MENU - accueil puis confirmation de session."""
        if session.state in ('choose_salle', 'choose_date', 'choose_time', 'choose_duration',
                             'choose_persons', 'choose_name', 'recap', 'awaiting_payment',
                             'payment_pending', 'awaiting_otp'):
            return [self._msg_text(
                f"*{tenant.name}* - réservation en cours.\n"
                "Tapez *ANNULER* pour arrêter, ou continuez votre choix."
            )]
        if session.state == 'tenant_menu':
            return [self._msg_text(self._tenant_numbered_menu_text(tenant))]
        session.write({'state': 'tenant_intro'})
        return [self._msg_text(self._tenant_intro_text(tenant))]

    @api.model
    def _tenant_intro_text(self, tenant, lang=None):
        lang = normalize_lang(lang)
        return t('tenant_intro', lang, name=tenant.name, code=tenant.code)

    @api.model
    def _tenant_numbered_menu_text(self, tenant=None, lang=None):
        tenant = tenant or self.env['sedana.whatsapp.client'].browse()
        lang = normalize_lang(lang)
        cfg = self._config(tenant)
        title = tenant.name if tenant else 'Assistant'
        return t(
            'tenant_menu', lang,
            title=title,
            booking_url=cfg.get('booking_url', ''),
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
        lang = self._lang(session)
        if self._is_yes(body_lower):
            session.write({'state': 'tenant_menu'})
            return [self._msg_text(self._tenant_numbered_menu_text(tenant, lang=lang))]
        if self._is_no(body_lower):
            session.clear_tenant()
            return [self._msg_text(self._hub_global_menu_text(lang=lang))]
        return [self._msg_text(
            self._tenant_intro_text(tenant, lang=lang) + "\n\n"
            + t('tenant_intro_retry', lang)
        )]

    @api.model
    def _handle_tenant_menu_choice(self, session, body, tenant):
        """Interprète 1/2/3/0 dans le menu numéroté. Retourne None si pas un choix menu."""
        body_lower = (body or '').strip().lower()
        lang = self._lang(session)
        if body_lower in ('0', 'global', 'global menu', 'menu global'):
            session.cancel()
            session.clear_tenant()
            return [self._msg_text(self._hub_global_menu_text(lang=lang))]
        if body_lower == '1' or self._wants_reservation(body_lower):
            session.cancel()
            session.write({'state': 'idle', 'tenant_code': tenant.code})
            session.set_tenant(tenant.code)
            result = session.start_booking()
            if result == 'otp_sent':
                return []
            return self._step_choose_salle(session)
        if body_lower == '2' or body_lower in ('salles', 'salle', 'rooms'):
            return self._salles_list_messages(tenant)
        if body_lower == '3' or self._wants_follow_reservation(body_lower):
            return self._handle_follow_reservation(session, tenant, body)
        if body_lower == '4' or (
            body_lower in ('venir', 'adresse', 'localisation', 'location', 'maps', 'plan', 'itinéraire', 'itineraire')
        ):
            return self._venue_location_request_messages(tenant, lang=lang, session=session)
        if body_lower == '5' or body_lower in ('payer', 'paiement', 'pay'):
            return self._handle_pay_command(session, tenant, body)
        if body_lower in ('menu', 'aide', 'help'):
            return [self._msg_text(self._tenant_numbered_menu_text(tenant, lang=lang))]
        return None

    @api.model
    def _flow_release_to_hub(self, session):
        """Action flow release_to_hub - retour menu SEDANA PLUS."""
        lang = self._lang(session) if session else 'fr'
        if session:
            session.cancel()
            session.clear_tenant()
        return [self._msg_text(self._hub_global_menu_text(lang=lang))]

    @api.model
    def _hub_global_menu_text(self, lang=None):
        lang = normalize_lang(lang)
        client = self.env['sedana.whatsapp.client'].get_local()
        name = client.name if client else 'Rossignol Karaoké'
        return t('hub_global_menu', lang, name=name)

    @api.model
    def _global_menu_text(self, lang=None):
        return self._hub_global_menu_text(lang=lang)

    @api.model
    def _session_status_text(self, session, tenant):
        """Résumé de la session en cours (réponse à MENU / code seul)."""
        lang = self._lang(session)
        label = t('state_labels', lang, state=session.state) or session.state
        lines = [
            t('session_status_header', lang, name=tenant.name),
            '',
            label,
        ]
        if session.reservation_id:
            lines.append(t('ref_label', lang, ref=session.reservation_id.reference))
        if session.salle_id:
            lines.append(t('room_label', lang, name=session.salle_id.name))
        lines.extend([
            '',
            t('session_cancel_hint', lang),
            t('session_menu_hint', lang),
        ])
        return '\n'.join(lines)

    @api.model
    def _tenant_required_text(self, in_flow=False, lang=None):
        lang = normalize_lang(lang)
        client = self.env['sedana.whatsapp.client'].get_local()
        name = client.name if client else 'Rossignol Karaoké'
        lines = t('tenant_required', lang, name=name).split('\n')
        if in_flow:
            lines.extend(['', t('tenant_required_flow', lang)])
        return '\n'.join(lines)

    @api.model
    def _unknown_command_text(self, tenant, lang=None):
        lang = normalize_lang(lang)
        if tenant:
            return t('unknown', lang) + self._tenant_numbered_menu_text(tenant, lang=lang)
        return t('unknown_no_tenant', lang)

    @api.model
    def _salle_image_url(self, salle_id):
        base = self._odoo_base_url().rstrip('/')
        if self.env['sedana.baileys.client']._is_local_url(base):
            import os
            base = (
                os.environ.get('ODOO_PUBLIC_URL')
                or os.environ.get('PUBLIC_API_URL')
                or 'https://api-rossignol.sedana.cc'
            ).rstrip('/')
        return f"{base}/api/v1/salles/{salle_id}/image"

    @api.model
    def _salle_short_description(self, salle):
        if not salle.description:
            return ''
        text = re.sub(r'<[^>]+>', ' ', salle.description or '')
        text = re.sub(r'\s+', ' ', text).strip()
        return text[:220] + ('…' if len(text) > 220 else '')

    @api.model
    def _salle_promo_caption(self, salle, index=None):
        cap = f"{int(salle.capacite_min)}-{int(salle.capacite_max)} pers."
        price = self._format_price(salle.tarif_horaire)
        prefix = self._choice_line(index, salle.name) if index else f"*{salle.name}*"
        lines = [prefix, f"{cap} - {price}/h"]
        if salle.equipement_summary and salle.equipement_summary != 'Aucun équipement':
            lines.append(f"🎤 {salle.equipement_summary}")
        desc = self._salle_short_description(salle)
        if desc:
            lines.append(desc)
        return '\n'.join(lines)

    @api.model
    def _format_date_fr(self, d):
        return f"{JOURS_FR[d.weekday()]} {d.day} {MOIS_FR[d.month]}"

    @api.model
    def _format_price(self, amount):
        return f"{int(amount):,} FCFA".replace(',', ' ')

    @api.model
    def _menu_text(self, tenant=None):
        tenant = tenant or self.env['sedana.whatsapp.client'].browse()
        cfg = self._config(tenant)
        code = tenant.code if tenant else 'ROSSIGNOL'
        title = tenant.name if tenant else 'Assistant WhatsApp'
        return (
            f"*{title} - Assistant WhatsApp*\n\n"
            f"• *{code} RESERVER* - réserver pas à pas (salles, dates, paiement)\n"
            f"• *{code} SALLES* - liste des salles\n"
            "• *ANNULER* - annuler la réservation en cours\n"
            f"• *{code} AIDE* - ce menu\n\n"
            f"Site web : {cfg.get('booking_url', '')}"
        )

    @api.model
    def _salles_list_text(self, tenant=None):
        """Texte seul (fallback) - préférer _salles_list_messages pour WhatsApp."""
        salles = self.env['rossignol.salle'].sudo().search(
            [('active', '=', True)], order='sequence, name',
        )
        if not salles:
            return "Aucune salle active."
        lines = ["*Salles disponibles :*"]
        for i, salle in enumerate(salles, 1):
            lines.append(self._salle_promo_caption(salle, index=i))
        lines.append("\nTapez *1* pour réserver.")
        return '\n'.join(lines)

    @api.model
    def _salles_catalog_url(self, tenant=None):
        """Page publique avec photos, tarifs et équipements."""
        cfg = self._config(tenant)
        booking = (cfg.get('booking_url') or '').strip().rstrip('/')
        if booking.endswith('/reservation'):
            return f"{booking[:-len('/reservation')]}/#salles"
        if booking:
            return f'{booking}/#salles'
        return 'https://rossignol.sedana.cc/#salles'

    @api.model
    def _supports_media_carousel(self):
        provider = self.env['sedana.baileys.client'].get_whatsapp_provider()
        return provider in ('cloud_360', 'wa_hub')

    @api.model
    def _salles_carousel_message(self, tenant=None, salles=None):
        """Carrousel 360dialog - 2 à 10 salles avec photo, CTA réserver."""
        tenant = tenant or self.env['sedana.whatsapp.client'].browse()
        salles = salles or self.env['rossignol.salle'].sudo().search(
            [('active', '=', True)], order='sequence, name',
        )
        picturable = salles.filtered('image_principale')
        if len(picturable) < 2:
            picturable = salles
        if len(picturable) < 2:
            return None

        catalog_url = self._salles_catalog_url(tenant)
        cards = []
        for idx, salle in enumerate(picturable[:10]):
            cap = f"{int(salle.capacite_min)}-{int(salle.capacite_max)} pers."
            price = self._format_price(salle.tarif_horaire)
            card_body = f"*{salle.name}*\n{cap} - {price}/h"
            equip = salle.equipement_summary
            if equip and equip != 'Aucun équipement':
                card_body += f"\n🎤 {equip}"
            cards.append({
                'card_index': idx,
                'header_type': 'image',
                'media_url': self._salle_image_url(salle.id),
                'body': card_body[:160],
                'button_type': 'cta_url',
                'cta_display_text': 'Réserver',
                'cta_url': catalog_url,
            })
        if len(cards) < 2:
            return None
        return self._msg_interactive_media_carousel(
            "*Nos salles - Rossignol Karaoké*\n\n"
            "Faites défiler les cartes pour découvrir nos espaces karaoké.\n"
            "Tapez *1* pour réserver ou *MENU* pour revenir.",
            cards,
        )

    @api.model
    def _salles_list_messages(self, tenant=None):
        """Menu 2 / SALLES - carrousel 360dialog ou liste texte + CTA."""
        tenant = tenant or self.env['sedana.whatsapp.client'].browse()
        salles = self.env['rossignol.salle'].sudo().search(
            [('active', '=', True)], order='sequence, name',
        )
        if not salles:
            return [self._msg_text("Aucune salle active pour le moment.")]

        if self._supports_media_carousel():
            carousel = self._salles_carousel_message(tenant, salles)
            if carousel:
                return [carousel]

        catalog_url = self._salles_catalog_url(tenant)
        lines = [
            "*Nos salles - Rossignol Karaoké*\n",
            "Photos, capacité, tarifs et équipements sur notre site.\n",
        ]
        for i, salle in enumerate(salles, 1):
            cap = f"{int(salle.capacite_min)}-{int(salle.capacite_max)} pers."
            price = self._format_price(salle.tarif_horaire)
            lines.append(self._choice_line(
                i, f"{salle.name} - {cap} - {price}/h",
            ))
        lines.append("\nTapez *1* pour réserver une salle.")
        return [self._msg_interactive_cta_url(
            '\n'.join(lines),
            'Voir les salles',
            catalog_url,
        )]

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
            return self._step_choose_salle(session, intro='Code validé !')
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
            "En attente de votre code.\n"
            "Ouvrez le *lien* dans le message précédent, ou répondez *CODE 123456*.\n"
            "Tapez *ANNULER* pour arrêter."
        )]

    # --- Étapes ---

    @api.model
    def _step_choose_salle(self, session, intro=''):
        salles = self.env['rossignol.salle'].sudo().search([('active', '=', True)], order='sequence, name')
        if not salles:
            return [self._msg_text("Aucune salle disponible pour le moment.")]

        tenant = session.get_client()
        self._save_pending(session, {
            'salles': [{'id': s.id, 'name': s.name} for s in salles],
        })
        session.write({'state': 'choose_salle'})

        lines = []
        if intro:
            lines.append(intro.strip())
            lines.append('')
        lines.append("*Choisissez une salle* (répondez par le numéro) :")
        for i, salle in enumerate(salles, 1):
            cap = f"{int(salle.capacite_min)}-{int(salle.capacite_max)} pers."
            price = self._format_price(salle.tarif_horaire)
            lines.append(self._choice_line(
                i, f"{salle.name} - {cap} - {price}/h",
            ))
        lines.append("\n_Tapez le numéro (ex: *1*) ou *ANNULER*_")
        catalog_url = self._salles_catalog_url(tenant)
        return [self._msg_interactive_cta_url(
            '\n'.join(lines),
            'Voir les salles',
            catalog_url,
        )]

    @api.model
    def _handle_choose_salle(self, session, body):
        pending = self._load_pending(session)
        salles = pending.get('salles', [])
        idx = self._parse_choice(body, len(salles))
        if not idx:
            return [self._msg_text(
                "Numéro invalide. Répondez par le numéro de la liste (ex: *1*)."
            )]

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

        lines = [f"*Dates disponibles - {session.salle_id.name} :*\n"]
        for i, d in enumerate(available[:10], 1):
            lines.append(self._choice_line(i, self._format_date_fr(d)))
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

        lines = [f"*Heures disponibles - {self._format_date_fr(session.date_reservation)} :*\n"]
        for i, h in enumerate(hours[:12], 1):
            lines.append(self._choice_line(i, h))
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
            lines.append(self._choice_line(i, f"{d}h - {self._format_price(montant)}"))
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
    def _parse_person_count(self, body):
        text = (body or '').strip()
        if text.isdigit():
            return int(text)
        match = re.search(r'\b(\d{1,2})\b', text)
        return int(match.group(1)) if match else None

    @api.model
    def _handle_choose_persons(self, session, body):
        nb = self._parse_person_count(body)
        if nb is None:
            return [self._msg_text(
                "Entrez un nombre valide (ex: *4* ou *4 personnes*)."
            )] + self._step_choose_persons(session)
        salle = session.salle_id
        if nb < salle.capacite_min or nb > salle.capacite_max:
            return [self._msg_text(
                f"La salle accepte {int(salle.capacite_min)} à {int(salle.capacite_max)} personnes."
            )] + self._step_choose_persons(session)

        session.write({'nb_personnes': nb, 'state': 'choose_name'})
        return [self._msg_text(
            f"Parfait - *{nb}* personne(s).\n\nQuel est votre *prénom* ?"
        )]

    @api.model
    def _handle_choose_name(self, session, body):
        prenom = body.strip()
        if len(prenom) < 2 or not re.match(
            r"^[\w\s\-'’àâäéèêëïîôùûüçÀÂÄÉÈÊËÏÎÔÙÛÜÇ]+$",
            prenom,
            re.UNICODE,
        ):
            return [self._msg_text(
                "Prénom invalide. Réessayez (lettres et tirets uniquement) :"
            )]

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
            f"{self._choice_line(1, 'OUI, enregistrer la réservation')}\n"
            f"{self._choice_line(2, 'ANNULER')}\n\n"
            f"_Vous recevrez une référence, puis pourrez payer quand vous voulez._"
        )]

    @api.model
    def _handle_recap(self, session, body):
        body_lower = (body or '').strip().lower()
        if self._is_no(body_lower):
            tenant = session.get_tenant()
            session.cancel()
            if tenant:
                session.write({'state': 'tenant_menu'})
                return [self._msg_text(
                    "Réservation annulée.\n\n"
                    + self._tenant_numbered_menu_text(tenant)
                )]
            return [self._msg_text("Réservation annulée.")]

        if not self._is_yes(body_lower) and body_lower not in (
            'oui', 'yes', 'ok', 'confirmer', 'valider',
        ):
            return [self._msg_text(
                f"Répondez {self._choice_line(1, 'OUI')} ou {self._choice_line(2, 'ANNULER')}."
            )] + self._step_recap(session)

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
        payment = self._get_or_create_payment(session, reservation)
        checkout_url = self._resolve_payment_checkout_url(payment.reference, tenant=tenant)
        session.write({
            'state': 'payment_pending',
            'reservation_id': reservation.id,
            'payment_id': payment.id,
        })

        return [self._msg_payment_cta(reservation, payment, checkout_url)]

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
            if self._wants_pay(body_lower) or body_lower in ('lien', '1'):
                return self._send_payment_link(session, session.reservation_id, tenant)
            if body_lower == '2':
                return self._handle_awaiting_payment(session, 'annuler')

        payment = session.payment_id
        if payment and payment.state == 'expired':
            return self._send_payment_link(session, session.reservation_id, tenant)

        if payment and payment.state == 'pending' and session.reservation_id:
            checkout_url = self._resolve_payment_checkout_url(payment.reference, tenant=tenant)
            return [self._msg_payment_link_cta(session.reservation_id, payment, checkout_url)]

        ref = session.reservation_id.reference if session.reservation_id else '-'
        return [self._msg_text(
            f"Paiement en attente - *{ref}*\n\n"
            f"{self._choice_line(1, 'PAYER maintenant')}\n"
            f"{self._choice_line(2, 'ANNULER')}\n\n"
            f"Lien expiré ? Tapez *PAYER* ou *PAYER {ref}*"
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