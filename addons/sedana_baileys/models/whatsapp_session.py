# -*- coding: utf-8 -*-
import secrets
import uuid
from datetime import timedelta

from odoo import api, fields, models

from .whatsapp_creneaux import WhatsAppCreneauxHelper

SESSION_TTL_MINUTES = 30


class WhatsAppSession(models.Model):
    _name = 'sedana.whatsapp.session'
    _description = 'Session de réservation WhatsApp'
    _order = 'last_activity desc'

    STATES = [
        ('idle', 'Inactif'),
        ('tenant_intro', 'Accueil client'),
        ('tenant_menu', 'Menu client actif'),
        ('awaiting_otp', 'En attente OTP'),
        ('choose_salle', 'Choix salle'),
        ('choose_date', 'Choix date'),
        ('choose_time', 'Choix heure'),
        ('choose_duration', 'Choix durée'),
        ('choose_persons', 'Nombre de personnes'),
        ('choose_name', 'Prénom'),
        ('recap', 'Récapitulatif'),
        ('awaiting_payment', 'En attente de paiement'),
        ('payment_pending', 'Paiement en attente'),
        ('follow_reservation', 'Suivi réservation'),
        ('awaiting_user_location', 'Attente position utilisateur'),
        ('completed', 'Terminé'),
    ]

    phone = fields.Char(string='Téléphone', required=True, index=True)
    whatsapp_jid = fields.Char(string='JID WhatsApp', index=True)
    message_channel = fields.Selection(
        [('baileys', 'Baileys'), ('cloud', 'Cloud API')],
        string='Canal WhatsApp',
    )
    tenant_code = fields.Char(string='Code établissement', index=True)
    state = fields.Selection(STATES, string='État', default='idle', required=True)
    session_id = fields.Char(string='ID session hold', index=True)
    booking_token = fields.Char(string='Jeton vérification')

    salle_id = fields.Many2one('rossignol.salle', string='Salle')
    date_reservation = fields.Date(string='Date')
    heure_debut = fields.Char(string='Heure début')
    duree_heures = fields.Integer(string='Durée (h)')
    nb_personnes = fields.Integer(string='Personnes')
    client_prenoms = fields.Char(string='Prénom client')

    date_debut = fields.Datetime(string='Début créneau')
    date_fin = fields.Datetime(string='Fin créneau')
    montant_total = fields.Float(string='Montant')

    reservation_id = fields.Many2one('rossignol.reservation', string='Réservation')
    payment_id = fields.Many2one('sedana.payment.session', string='Paiement')

    creneaux_snapshot = fields.Text(string='Snapshot créneaux')
    pending_choices = fields.Text(string='Choix en cours (JSON)')
    lang = fields.Selection(
        [('fr', 'Français'), ('en', 'English')],
        string='Langue',
        default='fr',
    )
    last_activity = fields.Datetime(string='Dernière activité', default=fields.Datetime.now)
    active = fields.Boolean(string='Active', default=True)

    @api.model
    def normalize_phone(self, phone):
        return self.env['sedana.otp.verification'].normalize_phone(phone)

    @api.model
    def get_or_create(self, phone, jid=None, channel=None):
        normalized = self.normalize_phone(phone) if phone else False
        if jid:
            by_jid = self.search([
                ('whatsapp_jid', '=', jid),
                ('active', '=', True),
            ], limit=1)
            if by_jid:
                by_jid._touch()
                updates = {}
                if normalized and by_jid.phone != normalized:
                    updates['phone'] = normalized
                if channel:
                    updates['message_channel'] = channel
                if updates:
                    by_jid.write(updates)
                return by_jid

        if not normalized:
            normalized = f'jid:{jid}' if jid else 'unknown'

        session = self.search([
            ('phone', '=', normalized),
            ('active', '=', True),
            ('state', 'not in', ['completed', 'idle']),
        ], limit=1)
        if session:
            session._touch()
            updates = {}
            if jid:
                updates['whatsapp_jid'] = jid
            if channel:
                updates['message_channel'] = channel
            if updates:
                session.write(updates)
            return session

        session = self.search([
            ('phone', '=', normalized),
            ('active', '=', True),
        ], limit=1)
        if not session:
            session = self.create({
                'phone': normalized,
                'whatsapp_jid': jid,
                'message_channel': channel,
                'session_id': f'wa-{uuid.uuid4().hex}',
                'state': 'idle',
            })
        else:
            session._touch()
            updates = {}
            if jid:
                updates['whatsapp_jid'] = jid
            if channel:
                updates['message_channel'] = channel
            if updates:
                session.write(updates)
        return session

    def _reply_jid(self):
        self.ensure_one()
        return self.whatsapp_jid or None

    def _send_text(self, text):
        self.ensure_one()
        return self.env['sedana.whatsapp.outbound'].send_text(
            self.phone if not self.phone.startswith('jid:') else None,
            text,
            jid=self._reply_jid(),
            channel=self.message_channel,
        )

    def _touch(self):
        self.write({'last_activity': fields.Datetime.now()})

    def _is_whatsapp_booking_channel(self):
        self.ensure_one()
        return self.message_channel in ('baileys', 'cloud')

    def _booking_requires_otp(self):
        self.ensure_one()
        Otp = self.env['sedana.otp.verification']
        if self._is_whatsapp_booking_channel():
            return False
        return Otp.is_otp_required()

    def reset_booking(self, keep_token=False):
        vals = {
            'state': 'choose_salle' if (keep_token and self.booking_token) or not self._booking_requires_otp() else 'idle',
            'salle_id': False,
            'date_reservation': False,
            'heure_debut': False,
            'duree_heures': 0,
            'nb_personnes': 0,
            'client_prenoms': False,
            'date_debut': False,
            'date_fin': False,
            'montant_total': 0,
            'pending_choices': False,
            'creneaux_snapshot': False,
        }
        if not keep_token:
            vals['booking_token'] = False
        if self.salle_id and self.session_id:
            from odoo.addons.rossignol_booking.models.creneaux_hold import CreneauxHold
            CreneauxHold.release(self.salle_id.id, self.session_id)
        self.write(vals)

    def set_tenant(self, tenant_code):
        self.ensure_one()
        code = self.env['sedana.whatsapp.client'].normalize_code(tenant_code)
        if self.tenant_code == code:
            return
        if self.state not in ('idle', 'completed'):
            self.cancel()
        self.write({'tenant_code': code})

    def clear_tenant(self):
        self.ensure_one()
        self.write({'tenant_code': False, 'state': 'idle'})

    @api.model
    def _hub_idle_states(self):
        return ('idle', 'completed', 'tenant_intro', 'tenant_menu', 'awaiting_user_location')

    def action_force_global_menu(self):
        self.ensure_one()
        self.cancel()
        self.clear_tenant()
        Bot = self.env['sedana.whatsapp.bot'].sudo()
        text = Bot._global_menu_text()
        self.env['sedana.whatsapp.outbound'].sudo().send_text(
            self.phone if not self.phone.startswith('jid:') else None,
            text,
            jid=self._reply_jid(),
            channel=self.message_channel,
        )
        return True

    def effective_lang(self):
        self.ensure_one()
        from .wa_i18n import normalize_lang
        return normalize_lang(self.lang)

    def set_lang(self, lang_code):
        self.ensure_one()
        from .wa_i18n import normalize_lang
        self.write({'lang': normalize_lang(lang_code)})

    def set_client(self, client_code):
        return self.set_tenant(client_code)

    def get_tenant(self):
        self.ensure_one()
        if not self.tenant_code:
            return self.env['sedana.whatsapp.client'].browse()
        return self.env['sedana.whatsapp.client'].get_by_code(self.tenant_code)

    def get_client(self):
        return self.get_tenant()

    def release_payment_wait(self, notify=False, reservation_ref=None):
        """Expire le lien de paiement sans annuler la réservation pending."""
        self.ensure_one()
        ref = reservation_ref or (
            self.reservation_id.reference if self.reservation_id else None
        )
        if self.payment_id and self.payment_id.state == 'pending':
            self.payment_id.action_expire()
        next_state = 'tenant_menu' if self.tenant_code else 'idle'
        self.write({
            'state': next_state,
            'salle_id': False,
            'date_reservation': False,
            'heure_debut': False,
            'duree_heures': 0,
            'nb_personnes': 0,
            'client_prenoms': False,
            'date_debut': False,
            'date_fin': False,
            'montant_total': 0,
            'pending_choices': False,
            'creneaux_snapshot': False,
            'reservation_id': False,
            'payment_id': False,
        })
        if notify and ref:
            self._send_text(
                f"Session WhatsApp expirée. Votre réservation *{ref}* reste en attente.\n"
                f"Pour payer, tapez *PAYER {ref}* ou *5* depuis le menu."
            )

    def cancel(self, keep_pending_reservation=False):
        if self.salle_id and self.session_id:
            from odoo.addons.rossignol_booking.models.creneaux_hold import CreneauxHold
            CreneauxHold.release(self.salle_id.id, self.session_id)
        if self.payment_id and self.payment_id.state == 'pending':
            self.payment_id.action_expire()
        if (
            not keep_pending_reservation
            and self.reservation_id
            and self.reservation_id.state == 'pending'
        ):
            self.reservation_id.write({
                'state': 'cancelled',
                'motif_annulation': 'Annulation session WhatsApp',
            })
        self.write({
            'state': 'idle',
            'active': True,
            'booking_token': False,
            'reservation_id': False,
            'payment_id': False,
        })

    def start_booking(self):
        self.ensure_one()
        Otp = self.env['sedana.otp.verification']
        if not self._booking_requires_otp():
            token = self.booking_token
            if not token:
                token = Otp.issue_trusted_whatsapp_booking_token(self.phone)
            self.write({
                'booking_token': token,
                'state': 'choose_salle',
            })
            return 'ready'
        if Otp.is_otp_required() and not self.booking_token:
            Otp.send_otp(self.phone, 'whatsapp', whatsapp_session_id=self.id)
            self.write({'state': 'awaiting_otp'})
            return 'otp_sent'
        self.write({'state': 'choose_salle'})
        return 'ready'

    def store_otp_token(self, token):
        self.write({
            'booking_token': token,
            'state': 'choose_salle',
        })

    def refresh_creneaux(self):
        """Vérifie si le créneau sélectionné est toujours disponible."""
        self.ensure_one()
        if not self.salle_id or self.state not in (
            'choose_date', 'choose_time', 'choose_duration', 'choose_persons',
            'choose_name', 'recap', 'payment_pending',
        ):
            return None

        start = self.date_reservation or fields.Date.today()
        end = start + timedelta(days=14)
        data = WhatsAppCreneauxHelper.fetch_creneaux_data(
            self.env, self.salle_id.id, start, end, exclude_session_id=self.session_id
        )
        if not data:
            return None

        snapshot = WhatsAppCreneauxHelper.snapshot_json(data)
        changed = self.creneaux_snapshot and self.creneaux_snapshot != snapshot

        if self.date_reservation and self.heure_debut and self.duree_heures:
            occupes = data['creneaux_occupes']
            horaires = data['horaires']
            still_free = WhatsAppCreneauxHelper.is_slot_free(
                self.date_reservation,
                self.heure_debut,
                self.duree_heures,
                occupes,
                horaires,
            )
            if not still_free:
                if self.salle_id and self.session_id:
                    from odoo.addons.rossignol_booking.models.creneaux_hold import CreneauxHold
                    CreneauxHold.release(self.salle_id.id, self.session_id)
                self.write({
                    'heure_debut': False,
                    'duree_heures': 0,
                    'date_debut': False,
                    'date_fin': False,
                    'montant_total': 0,
                    'state': 'choose_date',
                    'creneaux_snapshot': snapshot,
                })
                return 'slot_lost'

        self.write({'creneaux_snapshot': snapshot})
        return 'changed' if changed else 'ok'

    @api.model
    def cron_expire_sessions(self):
        """Expire les sessions inactives et les paiements en attente."""
        if not self.env['sedana.baileys.client'].proactive_messages_enabled():
            return
        cutoff = fields.Datetime.now() - timedelta(minutes=SESSION_TTL_MINUTES)
        sessions = self.search([
            ('active', '=', True),
            ('state', 'not in', ['idle', 'completed']),
            ('last_activity', '<', cutoff),
        ])
        for session in sessions:
            if session.state in ('awaiting_payment', 'payment_pending'):
                session.release_payment_wait(notify=True)
                continue
            session.cancel()
            session._send_text(
                "Session expirée (30 min d'inactivité). Tapez *RESERVER* pour recommencer.",
            )

    @api.model
    def cron_check_creneaux(self):
        """Notifie les utilisateurs si leur créneau n'est plus disponible."""
        if not self.env['sedana.baileys.client'].proactive_messages_enabled():
            return
        sessions = self.search([
            ('active', '=', True),
            ('state', 'in', ['choose_time', 'choose_duration', 'choose_persons', 'choose_name', 'recap']),
            ('salle_id', '!=', False),
            ('date_reservation', '!=', False),
            ('heure_debut', '!=', False),
        ])
        for session in sessions:
            result = session.refresh_creneaux()
            if result == 'slot_lost':
                session._send_text(
                    "Le créneau que vous aviez sélectionné vient d'être pris.\n"
                    "Choisissez une nouvelle date - tapez le numéro ou *ANNULER*.",
                )