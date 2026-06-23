# -*- coding: utf-8 -*-
import json
import logging

from odoo import http
from odoo.http import request, Response

_logger = logging.getLogger(__name__)


class WhatsAppCloudWebhookController(http.Controller):

    @http.route(
        '/api/v1/whatsapp/cloud/webhook',
        type='http',
        auth='none',
        methods=['GET', 'POST'],
        csrf=False,
        cors='*',
    )
    def cloud_webhook(self):
        """Webhook 360dialog / Meta Cloud API (sandbox ou production)."""
        if request.httprequest.method == 'GET':
            return self._verify_subscription()

        try:
            raw = request.httprequest.data.decode('utf-8') or '{}'
            data = json.loads(raw)
        except (json.JSONDecodeError, UnicodeDecodeError):
            _logger.warning('WhatsApp Cloud webhook — JSON invalide')
            return Response('{}', status=200, mimetype='application/json')

        self._handle_payload(data)
        return Response('{}', status=200, mimetype='application/json')

    def _verify_subscription(self):
        mode = request.httprequest.args.get('hub.mode')
        token = request.httprequest.args.get('hub.verify_token')
        challenge = request.httprequest.args.get('hub.challenge')
        expected = request.env['sedana.whatsapp.cloud.client'].sudo()._config()['verify_token']

        if mode == 'subscribe' and token == expected and challenge:
            _logger.info('WhatsApp Cloud webhook vérifié')
            return Response(challenge, status=200, mimetype='text/plain')

        return Response('Forbidden', status=403, mimetype='text/plain')

    def _handle_payload(self, data):
        entries = data.get('entry') or []
        if entries:
            for entry in entries:
                for change in entry.get('changes', []):
                    value = change.get('value') or {}
                    self._process_value(value)
            return

        self._process_value(data)

    def _process_value(self, value):
        for status in value.get('statuses', []):
            if status.get('status') == 'failed':
                _logger.error('WhatsApp Cloud échec envoi : %s', status)

        Cloud = request.env['sedana.whatsapp.cloud.client'].sudo()
        Router = request.env['sedana.whatsapp.router'].sudo()

        for msg in value.get('messages', []):
            msg_type = msg.get('type')
            if msg_type != 'text':
                _logger.info('WhatsApp Cloud message ignoré (type=%s)', msg_type)
                continue

            from_digits = msg.get('from', '')
            if not from_digits:
                continue

            phone = f'+{from_digits}'
            text = (msg.get('text') or {}).get('body', '')
            message_id = msg.get('id')

            _logger.info('WhatsApp Cloud entrant %s : %s', phone, text)

            if message_id and str(message_id).startswith('wamid.'):
                Cloud.mark_read(message_id)

            replies = Router.route_inbound(
                phone, text, channel='cloud', message_id=message_id,
            )
            if replies:
                Outbound = request.env['sedana.whatsapp.outbound'].sudo()
                sent = Outbound.send_messages(phone, replies, channel='cloud')
                if sent:
                    _logger.info(
                        'WhatsApp Cloud — %s réponse(s) envoyée(s) vers %s',
                        len(replies), phone,
                    )
                else:
                    _logger.error('WhatsApp Cloud — réponse non envoyée vers %s', phone)