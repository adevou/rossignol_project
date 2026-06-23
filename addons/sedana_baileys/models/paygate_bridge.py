# -*- coding: utf-8 -*-
import json
import logging

from odoo import fields, models

_logger = logging.getLogger(__name__)


class PaygateTransaction(models.Model):
    _inherit = 'paygate.transaction'

    payment_session_id = fields.Many2one(
        'sedana.payment.session',
        string='Session paiement Rossignol',
        index=True,
        ondelete='set null',
    )

    def _on_payment_success(self):
        super()._on_payment_success()
        PaymentSession = self.env['sedana.payment.session'].sudo()
        for tx in self:
            session = tx.payment_session_id
            if not session or not session.exists():
                try:
                    meta = json.loads(tx.metadata or '{}')
                except (TypeError, ValueError):
                    meta = {}
                sid = meta.get('payment_session_id')
                if sid:
                    session = PaymentSession.browse(int(sid))
            if not session or not session.exists() or session.state != 'pending':
                continue
            method = 'flooz' if tx.network == 'FLOOZ' else 'tmoney'
            try:
                session.action_confirm_payment(method, payer_phone=tx.phone_number)
            except Exception:
                _logger.exception(
                    'Confirmation réservation échouée pour PayGate %s', tx.reference,
                )