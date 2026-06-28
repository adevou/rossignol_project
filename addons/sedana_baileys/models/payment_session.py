# -*- coding: utf-8 -*-
import json
import os
import re
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import ValidationError

PAYMENT_TTL_MINUTES = 30
NETWORK_MAP = {
    'flooz': 'FLOOZ',
    'tmoney': 'TMONEY',
}


class PaymentSession(models.Model):
    _name = 'sedana.payment.session'
    _description = 'Session de paiement (Mobile Money)'
    _order = 'create_date desc'

    STATES = [
        ('pending', 'En attente'),
        ('paid', 'Payé'),
        ('expired', 'Expiré'),
        ('cancelled', 'Annulé'),
    ]

    reference = fields.Char(string='Référence', readonly=True, copy=False, default='Nouveau')
    reservation_id = fields.Many2one('rossignol.reservation', string='Réservation', required=True, ondelete='cascade')
    phone = fields.Char(string='Téléphone', required=True)
    amount = fields.Float(string='Montant (FCFA)', required=True)
    state = fields.Selection(STATES, string='État', default='pending', required=True)
    payment_method = fields.Selection([
        ('flooz', 'Flooz'),
        ('tmoney', 'T-Money'),
        ('demo', 'Démo'),
    ], string='Méthode')
    payer_phone = fields.Char(string='Téléphone paiement')
    expires_at = fields.Datetime(string='Expire à', required=True)
    paid_at = fields.Datetime(string='Payé à', readonly=True)
    whatsapp_session_id = fields.Many2one('sedana.whatsapp.session', string='Session WhatsApp')
    paygate_transaction_id = fields.Many2one(
        'paygate.transaction',
        string='Transaction PayGate',
        ondelete='set null',
        copy=False,
    )
    paygate_state = fields.Selection(
        related='paygate_transaction_id.state',
        string='État PayGate',
        readonly=True,
    )

    @api.model
    def create(self, vals):
        if vals.get('reference', 'Nouveau') == 'Nouveau':
            vals['reference'] = self.env['ir.sequence'].next_by_code('sedana.payment.session') or 'PAY-Nouveau'
        if not vals.get('expires_at'):
            vals['expires_at'] = fields.Datetime.now() + timedelta(minutes=PAYMENT_TTL_MINUTES)
        return super().create(vals)

    def action_confirm_payment(self, method, payer_phone=None):
        self.ensure_one()
        if self.state != 'pending':
            raise ValidationError('Ce paiement n\'est plus en attente')
        if fields.Datetime.now() > self.expires_at:
            self.action_expire()
            raise ValidationError('Ce lien de paiement a expiré')

        self.write({
            'state': 'paid',
            'payment_method': method,
            'payer_phone': payer_phone or self.phone,
            'paid_at': fields.Datetime.now(),
        })

        reservation = self.reservation_id
        if reservation.state == 'pending':
            reservation.action_confirm()

        wa_session = self.whatsapp_session_id
        if wa_session:
            wa_session._send_text(
                f"Paiement reçu ! Votre réservation *{reservation.reference}* est confirmée.\n"
                f"Salle : {reservation.salle_id.name}\n"
                f"Date : {reservation.date_debut.strftime('%d/%m/%Y %H:%M')}\n"
                f"À bientôt chez ROSSIGNOL !",
            )
        else:
            self.env['sedana.whatsapp.outbound'].send_text(
                self.phone,
                f"Paiement reçu ! Votre réservation *{reservation.reference}* est confirmée.\n"
                f"Salle : {reservation.salle_id.name}\n"
                f"Date : {reservation.date_debut.strftime('%d/%m/%Y %H:%M')}\n"
                f"À bientôt chez ROSSIGNOL !",
            )

        if self.whatsapp_session_id:
            self.whatsapp_session_id.write({'state': 'completed'})

        return True

    def action_expire(self):
        for payment in self:
            if payment.state != 'pending':
                continue
            payment.write({'state': 'expired'})

    @api.model
    def paygate_enabled(self):
        if os.environ.get('PAYGATE_ENABLED', 'true').lower() in ('0', 'false', 'no'):
            return False
        Provider = self.env['paygate.provider'].sudo()
        provider = Provider.sync_from_env()
        token = (provider.auth_token or '').strip() if provider else ''
        return bool(provider and token and token != 'CHANGE_ME_PAYGATE_TOKEN')

    @api.model
    def _normalize_mm_phone(self, phone):
        digits = re.sub(r'\D', '', phone or '')
        if digits.startswith('00'):
            digits = digits[2:]
        if digits.startswith('228'):
            return digits
        if len(digits) == 8:
            return f'228{digits}'
        return digits

    def action_initiate_paygate(self, method, payer_phone):
        self.ensure_one()
        if not self.paygate_enabled():
            raise ValidationError('PayGate non configuré sur cette plateforme.')
        if self.state != 'pending':
            raise ValidationError('Ce paiement n\'est plus en attente')
        if fields.Datetime.now() > self.expires_at:
            self.action_expire()
            raise ValidationError('Ce lien de paiement a expiré')

        network = NETWORK_MAP.get(method)
        if not network:
            raise ValidationError('Méthode de paiement invalide')

        phone = self._normalize_mm_phone(payer_phone)
        if len(phone) < 11:
            raise ValidationError('Numéro Mobile Money invalide')

        Provider = self.env['paygate.provider'].sudo()
        provider = Provider.search([('active', '=', True)], limit=1)
        if not provider:
            raise ValidationError('Provider PayGate introuvable')

        PaygateTx = self.env['paygate.transaction'].sudo()
        tx = self.paygate_transaction_id
        if tx and tx.state in ('pending', 'processing'):
            tx.check_payment_status()
            if tx.state == 'done':
                return self._paygate_initiate_result(tx, already_paid=True)
        if not tx or tx.state in ('cancel', 'error', 'done'):
            tx = PaygateTx.create({
                'provider_id': provider.id,
                'amount': self.amount,
                'phone_number': phone,
                'network': network,
                'description': (
                    f'Rossignol {self.reservation_id.reference} ({self.reference})'
                ),
                'payment_session_id': self.id,
                'metadata': json.dumps({
                    'payment_session_id': self.id,
                    'payment_reference': self.reference,
                    'reservation_reference': self.reservation_id.reference,
                }),
            })
            self.paygate_transaction_id = tx.id
        elif tx.state == 'draft':
            tx.write({'phone_number': phone, 'network': network})
            self.paygate_transaction_id = tx.id

        if tx.state == 'draft':
            tx.initiate_payment_api()

        return self._paygate_initiate_result(tx)

    def _paygate_initiate_result(self, tx, already_paid=False):
        self.ensure_one()
        if already_paid or tx.state == 'done':
            message = 'Paiement déjà reçu.'
        elif tx.state in ('pending', 'processing'):
            message = (
                'Demande envoyée sur votre téléphone. '
                'Validez le paiement Mobile Money pour confirmer la réservation.'
            )
        else:
            message = tx.state_message or 'Paiement en cours de traitement.'
        return {
            'paygate_enabled': True,
            'paygate_state': tx.state,
            'tx_reference': tx.paygate_tx_reference,
            'identifier': tx.identifier,
            'message': message,
            'payment_state': self.state,
        }

    def action_sync_paygate_status(self):
        self.ensure_one()
        tx = self.paygate_transaction_id
        if not tx:
            return False
        tx.check_payment_status()
        return tx.state == 'done'

    def to_dict(self):
        self.ensure_one()
        reservation = self.reservation_id
        return {
            'reference': self.reference,
            'state': self.state,
            'state_label': dict(self.STATES).get(self.state, ''),
            'amount': self.amount,
            'phone': self.phone,
            'payment_method': self.payment_method,
            'expires_at': self.expires_at.isoformat() if self.expires_at else None,
            'paid_at': self.paid_at.isoformat() if self.paid_at else None,
            'reservation': reservation.to_dict() if reservation else None,
            'paygate': {
                'enabled': self.paygate_enabled(),
                'state': self.paygate_transaction_id.state if self.paygate_transaction_id else None,
                'tx_reference': (
                    self.paygate_transaction_id.paygate_tx_reference
                    if self.paygate_transaction_id else None
                ),
            },
        }

    @api.model
    def complete_hub_payment_webhook(self, data):
        """Confirmation paiement depuis le hub SEDANA (PayGate central)."""
        ref = (data.get('payment_reference') or '').strip()
        if not ref:
            raise ValidationError('payment_reference requis')
        payment = self.sudo().search([('reference', '=', ref)], limit=1)
        if not payment:
            raise ValidationError('Paiement introuvable')
        if payment.state == 'paid':
            return {'confirmed': True, 'reference': ref, 'already_paid': True}
        if payment.state != 'pending':
            raise ValidationError('Ce paiement n\'est plus en attente')

        method = (data.get('payment_method') or 'flooz').strip().lower()
        if method not in ('flooz', 'tmoney'):
            method = 'flooz'
        payer_phone = (data.get('payer_phone') or payment.phone or '').strip()
        payment.action_confirm_payment(method, payer_phone=payer_phone or None)
        return {
            'confirmed': True,
            'reference': ref,
            'reservation_reference': payment.reservation_id.reference,
        }

    @api.model
    def cron_expire_payments(self):
        if not self.env['sedana.baileys.client'].proactive_messages_enabled():
            return
        now = fields.Datetime.now()
        payments = self.search([
            ('state', '=', 'pending'),
            ('expires_at', '<', now),
        ])
        for payment in payments:
            payment.action_expire()
            wa_session = payment.whatsapp_session_id
            ref = payment.reservation_id.reference
            msg = (
                f"Le lien de paiement pour *{ref}* a expiré.\n"
                f"Le créneau sera revérifié si vous retapez *PAYER {ref}*.\n"
                "Ou *5* depuis le menu pour payer une réservation."
            )
            if wa_session:
                if wa_session.state == 'payment_pending':
                    wa_session.write({
                        'state': 'tenant_menu' if wa_session.tenant_code else 'idle',
                        'payment_id': False,
                        'reservation_id': False,
                    })
                wa_session._send_text(msg)
            else:
                self.env['sedana.whatsapp.outbound'].send_text(payment.phone, msg)