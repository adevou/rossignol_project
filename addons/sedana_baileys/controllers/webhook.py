# -*- coding: utf-8 -*-
import json
import logging
import os

from odoo import http
from odoo.http import request

_logger = logging.getLogger(__name__)

from odoo.addons.rossignol_booking.controllers.main import (
    success_response,
    error_response,
    handle_exceptions,
)


class BaileysWebhookController(http.Controller):

    @http.route('/api/v1/baileys/incoming', type='http', auth='none', methods=['POST'], csrf=False, cors='*')
    @handle_exceptions
    def incoming_message(self):
        """Webhook appelé par le service Baileys à chaque message entrant."""
        api_key = request.httprequest.headers.get('X-API-Key', '')
        expected = os.environ.get('BAILEYS_API_KEY', 'change-me-baileys-key')
        config_key = request.env['ir.config_parameter'].sudo().get_param('sedana_baileys.api_key', expected)
        if api_key != config_key:
            return error_response('Non autorisé', 401)

        try:
            data = json.loads(request.httprequest.data.decode('utf-8'))
        except (json.JSONDecodeError, UnicodeDecodeError):
            return error_response('JSON invalide', 400)

        phone = data.get('phone')
        jid = data.get('jid')
        text = (data.get('text') or '').strip()
        if not phone and not jid:
            return error_response('phone ou jid requis', 400)
        if not text:
            return success_response({'handled': False, 'messages': [], 'reason': 'empty_message'})

        _logger.info('WhatsApp entrant %s (jid=%s) : %s', phone or '-', jid or '-', text)

        Bot = request.env['sedana.whatsapp.bot'].sudo()
        messages = Bot.handle_incoming(phone, text, jid=jid, channel='baileys')
        reply_jid = jid or Bot._get_reply_jid(phone)

        defer_send = request.httprequest.headers.get('X-Baileys-Defer-Send') == '1'
        sent = False
        if messages and not defer_send:
            Outbound = request.env['sedana.whatsapp.outbound'].sudo()
            Baileys = request.env['sedana.baileys.client'].sudo()
            status = Baileys.probe_status() or {}
            if status.get('connected'):
                sent = Baileys.send_messages(phone, messages, jid=reply_jid)
            if not sent:
                sent = Outbound.send_messages(
                    phone, messages, jid=reply_jid, channel='cloud',
                )
                if sent:
                    _logger.warning(
                        'Baileys indisponible - réponse envoyée via Cloud API vers %s',
                        phone or '-',
                    )
            if not sent:
                _logger.error(
                    'Échec envoi %s message(s) WhatsApp vers %s (jid=%s)',
                    len(messages), phone or '-', reply_jid or '-',
                )

        return success_response({
            'handled': True,
            'reply_sent': sent,
            'messages_count': len(messages) if messages else 0,
            'messages': messages or [],
            'reply_jid': reply_jid,
            'phone': phone,
        })

    @http.route('/api/v1/baileys/status', type='http', auth='none', methods=['GET'], csrf=False, cors='*')
    @handle_exceptions
    def baileys_status(self):
        status = request.env['sedana.baileys.client'].sudo().get_status()
        config = request.env['sedana.baileys.client']._config()
        return success_response({
            'connected': status.get('connected', False),
            'qr_pending': status.get('qr_pending', False),
        })