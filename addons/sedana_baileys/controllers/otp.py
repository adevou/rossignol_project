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
from odoo.addons.sedana_baileys.models.public_errors import otp_send_error, otp_verify_error


class OtpController(http.Controller):

    @http.route('/api/v1/otp/send', type='http', auth='none', methods=['POST'], csrf=False, cors='*')
    @handle_exceptions
    def send_otp(self):
        try:
            data = json.loads(request.httprequest.data.decode('utf-8'))
        except (json.JSONDecodeError, UnicodeDecodeError):
            return error_response('Corps de requête JSON invalide', 400)

        phone = data.get('phone')
        channel = data.get('channel', 'sms')
        if not phone:
            return error_response('phone est requis', 400)

        Otp = request.env['sedana.otp.verification'].sudo()
        try:
            result = Otp.send_otp(phone, channel)
        except ValidationError as exc:
            return error_response(otp_send_error(exc), 400, 'OTP_SEND_FAILED')

        return success_response({
            'phone': result['phone'],
            'expires_in_seconds': result['expires_in_seconds'],
        }, message='Code envoyé')

    @http.route('/api/v1/otp/verify', type='http', auth='none', methods=['POST'], csrf=False, cors='*')
    @handle_exceptions
    def verify_otp(self):
        try:
            data = json.loads(request.httprequest.data.decode('utf-8'))
        except (json.JSONDecodeError, UnicodeDecodeError):
            return error_response('Corps de requête JSON invalide', 400)

        phone = data.get('phone')
        code = data.get('code')
        if not phone or not code:
            return error_response('phone et code sont requis', 400)

        Otp = request.env['sedana.otp.verification'].sudo()
        try:
            result = Otp.verify_otp(phone, code)
        except ValidationError as exc:
            return error_response(otp_verify_error(exc), 400, 'OTP_INVALID')

        return success_response({
            'phone': result['phone'],
            'verification_token': result['verification_token'],
            'expires_at': result['expires_at'],
        }, message='Vérification réussie')

    @http.route('/api/v1/otp/required', type='http', auth='none', methods=['GET'], csrf=False, cors='*')
    @handle_exceptions
    def otp_required(self):
        Otp = request.env['sedana.otp.verification'].sudo()
        Baileys = request.env['sedana.baileys.client'].sudo()
        status = Baileys.get_status()
        return success_response({
            'otp_required': Otp.is_otp_required(),
            'whatsapp_available': Baileys._config().get('enabled') and status.get('connected', False),
        })