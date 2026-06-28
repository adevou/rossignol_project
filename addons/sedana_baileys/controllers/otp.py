# -*- coding: utf-8 -*-
import base64
import hashlib
import hmac
import json

from odoo import fields, http
from odoo.http import request
from odoo.exceptions import ValidationError

from odoo.addons.rossignol_booking.controllers.main import (
    success_response,
    error_response,
    handle_exceptions,
)
from odoo.addons.sedana_baileys.models.public_errors import otp_send_error, otp_verify_error


class OtpController(http.Controller):

    def _hub_api_keys(self):
        client = request.env['sedana.whatsapp.client'].sudo().get_local()
        if not client:
            return []
        keys = list(client.hub_api_key_ids.filtered('active').mapped('api_key'))
        legacy = (client.hub_api_key or '').strip()
        if legacy and legacy not in keys:
            keys.append(legacy)
        return [k for k in keys if k]

    def _verify_hub_signature(self, body_bytes):
        signature = (request.httprequest.headers.get('X-Hub-Signature') or '').strip()
        if not signature:
            return False
        for key in self._hub_api_keys():
            expected = 'sha256=' + hmac.new(
                key.encode('utf-8'), body_bytes, hashlib.sha256,
            ).hexdigest()
            if hmac.compare_digest(signature, expected):
                return True
        return False

    def _authorize_hub_callback(self, body_bytes):
        api_key = (request.httprequest.headers.get('X-API-Key') or '').strip()
        client = request.env['sedana.whatsapp.client'].sudo().get_local()
        if client and client.is_hub_api_key_valid(api_key):
            return True
        return self._verify_hub_signature(body_bytes)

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

        payload = {
            'phone': result['phone'],
            'expires_in_seconds': result['expires_in_seconds'],
            'brand': result.get('brand'),
            'service': result.get('service'),
        }
        if result.get('wa_otp_url'):
            payload['wa_otp_url'] = result['wa_otp_url']
        return success_response(payload, message='Code envoyé')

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

    @http.route(
        '/api/v1/otp/card/<path:access_token>',
        type='http', auth='none', methods=['GET'], csrf=False, cors='*',
    )
    @handle_exceptions
    def otp_card_image(self, access_token):
        """Image OTP fond blanc (lien temporaire pour WhatsApp Cloud API)."""
        token = (access_token or '').removesuffix('.png').strip()
        if not token:
            return error_response('Jeton invalide', 400)

        Otp = request.env['sedana.otp.verification'].sudo()
        record = Otp.search([('image_access_token', '=', token)], limit=1)
        if not record or not record.code_image:
            return error_response('Image introuvable ou expirée', 404)
        if record.expires_at < fields.Datetime.now():
            return error_response('Code expiré', 410)

        raw = record.code_image
        if isinstance(raw, bytes):
            image_bytes = base64.b64decode(raw)
        else:
            image_bytes = base64.b64decode(raw.encode('ascii') if isinstance(raw, str) else raw)
        return request.make_response(
            image_bytes,
            headers=[
                ('Content-Type', 'image/png'),
                ('Cache-Control', 'no-store, max-age=0'),
            ],
        )

    @http.route(
        '/api/v1/otp/wa/<string:web_token>',
        type='http', auth='none', methods=['GET'], csrf=False, cors='*',
    )
    @handle_exceptions
    def wa_otp_context(self, web_token):
        Otp = request.env['sedana.otp.verification'].sudo()
        try:
            result = Otp.get_wa_otp_context(web_token)
        except ValidationError as exc:
            return error_response(str(exc), 404, 'OTP_LINK_INVALID')

        return success_response(result)

    @http.route(
        '/api/v1/otp/wa/verify',
        type='http', auth='none', methods=['POST'], csrf=False, cors='*',
    )
    @handle_exceptions
    def wa_otp_verify(self):
        try:
            data = json.loads(request.httprequest.data.decode('utf-8'))
        except (json.JSONDecodeError, UnicodeDecodeError):
            return error_response('Corps de requête JSON invalide', 400)

        token = data.get('token')
        code = data.get('code')
        if not token or not code:
            return error_response('token et code sont requis', 400)

        defer_session = bool(data.get('hub_defer_session'))
        Otp = request.env['sedana.otp.verification'].sudo()
        try:
            result = Otp.verify_otp_web(token, code, defer_session=defer_session)
        except ValidationError as exc:
            return error_response(otp_verify_error(exc), 400, 'OTP_INVALID')

        payload = {
            'phone': result['phone'],
            'verification_token': result['verification_token'],
            'expires_at': result['expires_at'],
            'whatsapp_advanced': result['whatsapp_advanced'],
            'return_to_chat': result.get('return_to_chat', False),
        }
        if not defer_session and result.get('wa_return_url'):
            payload['wa_return_url'] = result['wa_return_url']
        return success_response(payload, message='Vérification réussie')

    @http.route(
        '/api/v1/otp/verified',
        type='http',
        auth='none',
        methods=['POST', 'OPTIONS'],
        csrf=False,
        cors='*',
    )
    @handle_exceptions
    def otp_verified_webhook(self):
        if request.httprequest.method == 'OPTIONS':
            return request.make_response('', headers=[
                ('Access-Control-Allow-Origin', '*'),
                ('Access-Control-Allow-Methods', 'POST, OPTIONS'),
                ('Access-Control-Allow-Headers', 'Content-Type, X-API-Key, X-Hub-Signature, X-Tenant-Code'),
            ])

        body_bytes = request.httprequest.data or b''
        if not self._authorize_hub_callback(body_bytes):
            return error_response('Non autorisé', 401, code='UNAUTHORIZED', request_obj=request)

        try:
            data = json.loads(body_bytes.decode('utf-8') or '{}')
        except (json.JSONDecodeError, UnicodeDecodeError):
            return error_response('Corps de requête JSON invalide', 400)

        Otp = request.env['sedana.otp.verification'].sudo()
        try:
            result = Otp.complete_hub_verified_webhook(data)
        except ValidationError as exc:
            return error_response(str(exc), 400, 'OTP_WEBHOOK_FAILED')

        return success_response(result, message='Session mise à jour')

    @http.route('/api/v1/otp/required', type='http', auth='none', methods=['GET'], csrf=False, cors='*')
    @handle_exceptions
    def otp_required(self):
        Otp = request.env['sedana.otp.verification'].sudo()
        Baileys = request.env['sedana.baileys.client'].sudo()
        status = Baileys.get_status()
        cfg = Baileys._config()
        return success_response({
            'otp_required': Otp.is_otp_required(),
            'whatsapp_available': cfg.get('enabled') and status.get('connected', False),
            'plus_otp_subscribed': Otp.is_plus_otp_subscribed(),
            'otp_brand': Otp._otp_brand(),
            'otp_service': Otp._otp_service(),
            'otp_web_path': '/wa/otp',
        })