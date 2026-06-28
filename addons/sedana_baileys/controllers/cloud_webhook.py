# -*- coding: utf-8 -*-
import json
import logging

from odoo import http
from odoo.http import request, Response

_logger = logging.getLogger(__name__)


class WhatsAppCloudWebhookController(http.Controller):
    """Webhook 360dialog direct sur Rossignol (sans passer par wa-hub-sedana)."""

    @http.route(
        '/api/v1/whatsapp/cloud/webhook',
        type='http',
        auth='none',
        methods=['GET', 'POST'],
        csrf=False,
        cors='*',
    )
    def cloud_webhook(self):
        Baileys = request.env['sedana.baileys.client'].sudo()
        provider = Baileys.get_whatsapp_provider()
        if provider != 'cloud_360':
            _logger.warning(
                'Webhook 360dialog ignoré - fournisseur actif « %s » (360dialog est sur le hub)',
                provider,
            )
            if request.httprequest.method == 'GET':
                return Response('Forbidden', status=403, mimetype='text/plain')
            return Response('{}', status=200, mimetype='application/json')

        if request.httprequest.method == 'GET':
            return self._verify_subscription()

        try:
            raw = request.httprequest.data.decode('utf-8') or '{}'
            data = json.loads(raw)
        except (json.JSONDecodeError, UnicodeDecodeError):
            _logger.warning('WhatsApp Cloud webhook - JSON invalide')
            return Response('{}', status=200, mimetype='application/json')

        self._handle_payload(data)
        return Response('{}', status=200, mimetype='application/json')

    def _verify_subscription(self):
        mode = request.httprequest.args.get('hub.mode')
        token = request.httprequest.args.get('hub.verify_token')
        challenge = request.httprequest.args.get('hub.challenge')
        expected = request.env['sedana.whatsapp.cloud.client'].sudo()._config()['verify_token']

        if mode == 'subscribe' and token == expected and challenge:
            _logger.info('WhatsApp Cloud webhook vérifié (Rossignol direct)')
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
        Bot = request.env['sedana.whatsapp.bot'].sudo()
        Outbound = request.env['sedana.whatsapp.outbound'].sudo()

        for msg in value.get('messages', []):
            msg_type = msg.get('type')
            if msg_type not in ('text', 'interactive', 'button', 'location'):
                _logger.info('WhatsApp Cloud message ignoré (type=%s)', msg_type)
                continue

            from_digits = msg.get('from', '')
            if not from_digits:
                continue

            phone = f'+{from_digits}'
            message_id = msg.get('id')

            if message_id and str(message_id).startswith('wamid.'):
                Cloud.mark_read(message_id)

            if msg_type == 'location':
                loc = msg.get('location') or {}
                lat, lng = loc.get('latitude'), loc.get('longitude')
                if lat is None or lng is None:
                    continue
                _logger.info('WhatsApp Cloud position %s : %s,%s', phone, lat, lng)
                messages = Bot.handle_client_location(
                    phone, lat, lng, channel='cloud',
                    name=loc.get('name') or '',
                    address=loc.get('address') or '',
                )
            else:
                if msg_type == 'text':
                    text = ((msg.get('text') or {}).get('body') or '').strip()
                elif msg_type == 'interactive':
                    interactive = msg.get('interactive') or {}
                    if interactive.get('type') == 'button_reply':
                        reply = interactive.get('button_reply') or {}
                        text = (reply.get('id') or reply.get('title') or '').strip()
                    elif interactive.get('type') == 'list_reply':
                        item = interactive.get('list_reply') or {}
                        text = (item.get('id') or item.get('title') or '').strip()
                    else:
                        text = ''
                else:
                    text = ((msg.get('button') or {}).get('text') or '').strip()

                if not text:
                    _logger.info('WhatsApp Cloud entrant %s ignoré (message vide)', phone)
                    continue

                _logger.info('WhatsApp Cloud entrant %s : %s', phone, text)
                messages = Bot.handle_incoming(phone, text, channel='cloud')

            if messages:
                Outbound.send_messages(phone, messages, channel='cloud')