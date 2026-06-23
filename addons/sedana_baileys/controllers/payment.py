# -*- coding: utf-8 -*-
import json

from odoo import http
from odoo.http import request
from odoo.exceptions import ValidationError

from odoo.addons.rossignol_booking.controllers.main import (
    success_response,
    error_response,
    handle_exceptions,
)
from odoo.addons.sedana_baileys.models.public_errors import payment_error


class PaymentController(http.Controller):

    @http.route('/api/v1/payments/<path:reference>', type='http', auth='none', methods=['GET'], csrf=False, cors='*')
    @handle_exceptions
    def get_payment(self, reference):
        Payment = request.env['sedana.payment.session'].sudo()
        payment = Payment.search([('reference', '=', reference)], limit=1)
        if not payment:
            return error_response('Paiement non trouvé', 404)

        if payment.state == 'pending' and payment.paygate_transaction_id:
            payment.action_sync_paygate_status()

        creneaux_status = None
        if payment.reservation_id:
            from odoo.addons.sedana_baileys.models.whatsapp_creneaux import WhatsAppCreneauxHelper
            res = payment.reservation_id
            available, _reason = WhatsAppCreneauxHelper.is_reservation_slot_still_available(
                request.env, res,
            )
            start = res.date_debut.date()
            data = WhatsAppCreneauxHelper.fetch_creneaux_data(
                request.env, res.salle_id.id, start, start,
            )
            creneaux_status = {
                'slot_available': available if res.state == 'pending' else True,
                'derniere_maj': data.get('derniere_maj') if data else None,
            }

        return success_response({
            'payment': payment.to_dict(),
            'creneaux_status': creneaux_status,
            'paygate_enabled': payment.paygate_enabled(),
        })

    @http.route('/api/v1/payments/<path:reference>/initiate', type='http', auth='none', methods=['POST'], csrf=False, cors='*')
    @handle_exceptions
    def initiate_payment(self, reference):
        try:
            data = json.loads(request.httprequest.data.decode('utf-8') or '{}')
        except (json.JSONDecodeError, UnicodeDecodeError):
            return error_response('JSON invalide', 400)

        method = data.get('payment_method', '')
        if method not in ('flooz', 'tmoney'):
            return error_response('Méthode de paiement invalide', 400)

        payer_phone = (data.get('payer_phone') or '').strip()
        if not payer_phone:
            return error_response('payer_phone requis pour Mobile Money', 400)

        Payment = request.env['sedana.payment.session'].sudo()
        payment = Payment.search([('reference', '=', reference)], limit=1)
        if not payment:
            return error_response('Paiement non trouvé', 404)

        try:
            result = payment.action_initiate_paygate(method, payer_phone)
        except ValidationError as exc:
            return error_response(payment_error(exc), 400, 'PAYMENT_FAILED')

        return success_response({
            'payment': payment.to_dict(),
            'paygate': result,
            'message': result.get('message'),
        })

    @http.route('/api/v1/payments/<path:reference>/confirm', type='http', auth='none', methods=['POST'], csrf=False, cors='*')
    @handle_exceptions
    def confirm_payment(self, reference):
        try:
            data = json.loads(request.httprequest.data.decode('utf-8') or '{}')
        except (json.JSONDecodeError, UnicodeDecodeError):
            return error_response('JSON invalide', 400)

        method = data.get('payment_method', 'demo')
        if method not in ('flooz', 'tmoney', 'demo'):
            return error_response('Méthode de paiement invalide', 400)

        Payment = request.env['sedana.payment.session'].sudo()
        payment = Payment.search([('reference', '=', reference)], limit=1)
        if not payment:
            return error_response('Paiement non trouvé', 404)

        if method in ('flooz', 'tmoney'):
            if payment.paygate_enabled():
                return error_response(
                    'Utilisez le flux PayGate (/initiate) pour Flooz et T-Money.',
                    400,
                    'USE_PAYGATE',
                )
            payer_phone = (data.get('payer_phone') or '').strip()
            if not payer_phone:
                return error_response('payer_phone requis pour Mobile Money', 400)
        else:
            import os
            if os.environ.get('RUNNING_ENV', 'development') == 'production':
                return error_response('Paiement démo désactivé en production', 403)
            payer_phone = None

        try:
            payment.action_confirm_payment(method, payer_phone=payer_phone or None)
        except ValidationError as exc:
            return error_response(payment_error(exc), 400, 'PAYMENT_FAILED')

        return success_response({
            'payment': payment.to_dict(),
            'message': 'Paiement confirmé. Votre réservation est validée.',
        })