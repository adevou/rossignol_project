# -*- coding: utf-8 -*-
import json
import logging
import os
import re
import urllib.error
import urllib.request

from odoo import api, models

_logger = logging.getLogger(__name__)

PARAM_PREFIX = 'sedana_baileys.'


class WhatsAppCloudClient(models.AbstractModel):
    _name = 'sedana.whatsapp.cloud.client'
    _description = 'Client HTTP WhatsApp Cloud API (360dialog)'

    @api.model
    def _config(self):
        ICP = self.env['ir.config_parameter'].sudo()

        def param(key, env_key=None, default=''):
            value = ICP.get_param(f'{PARAM_PREFIX}{key}')
            if value:
                return value
            if env_key:
                return os.environ.get(env_key, default)
            return default

        provider = param('whatsapp_provider', 'WHATSAPP_PROVIDER', 'baileys')
        if provider == 'wa_hub':
            return {
                'enabled': False,
                'api_key': '',
                'api_base': param(
                    'cloud_api_base',
                    'WHATSAPP_CLOUD_API_BASE',
                    'https://waba-v2.360dialog.io',
                ).rstrip('/'),
                'verify_token': param(
                    'cloud_verify_token', 'WHATSAPP_CLOUD_VERIFY_TOKEN', 'rossignol-cloud',
                ),
            }
        cloud_flag = param('cloud_enabled', 'WHATSAPP_CLOUD_ENABLED', 'false').lower() in (
            '1', 'true', 'yes',
        )
        enabled = provider == 'cloud_360' or cloud_flag
        api_key = param('cloud_api_key', 'WHATSAPP_CLOUD_API_KEY', '')
        api_base = param(
            'cloud_api_base',
            'WHATSAPP_CLOUD_API_BASE',
            'https://waba-v2.360dialog.io',
        ).rstrip('/')

        return {
            'enabled': enabled or bool(api_key),
            'api_key': api_key,
            'api_base': api_base,
            'verify_token': param('cloud_verify_token', 'WHATSAPP_CLOUD_VERIFY_TOKEN', 'rossignol-cloud'),
        }

    @api.model
    def _messages_path(self, api_base=None):
        """Sandbox : /v1/messages - production waba-v2 : /messages."""
        base = (api_base or self._config()['api_base']).rstrip('/')
        if 'waba-v2.360dialog.io' in base:
            return '/messages'
        return '/v1/messages'

    @api.model
    def _normalize_to(self, phone):
        digits = re.sub(r'\D', '', phone or '')
        if digits.startswith('00'):
            digits = digits[2:]
        return digits

    @api.model
    def _request(self, method, path, payload=None, api_base=None, api_key=None):
        config = self._config()
        key = api_key or config['api_key']
        base = (api_base or config['api_base']).rstrip('/')
        if not key:
            _logger.warning('WhatsApp Cloud API - clé absente')
            return None

        url = f"{base}{path}"
        data = json.dumps(payload or {}).encode('utf-8') if payload is not None else None
        headers = {
            'Content-Type': 'application/json',
            'Accept': 'application/json',
            'D360-API-KEY': key,
        }
        req = urllib.request.Request(url, data=data, method=method, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=30) as response:
                body = response.read().decode('utf-8')
                return json.loads(body) if body else {}
        except urllib.error.HTTPError as exc:
            error_body = exc.read().decode('utf-8', errors='replace')
            log = _logger.debug if exc.code in (403, 404) else _logger.error
            log('WhatsApp Cloud HTTP %s - %s', exc.code, error_body)
            try:
                return json.loads(error_body)
            except json.JSONDecodeError:
                return {'success': False, 'error': error_body}
        except Exception as exc:
            _logger.exception('WhatsApp Cloud erreur réseau : %s', exc)
            return None

    @api.model
    def send_text(self, phone, text):
        to_digits = self._normalize_to(phone)
        if not to_digits or not text:
            return False

        config = self._config()
        result = self._request('POST', self._messages_path(config['api_base']), {
            'messaging_product': 'whatsapp',
            'recipient_type': 'individual',
            'to': to_digits,
            'type': 'text',
            'text': {'preview_url': False, 'body': text},
        })
        return bool(result and result.get('messages'))

    @api.model
    def _send_message_payload(self, phone, payload):
        to_digits = self._normalize_to(phone)
        if not to_digits or not payload:
            return False
        config = self._config()
        body = dict(payload)
        body.setdefault('messaging_product', 'whatsapp')
        body.setdefault('recipient_type', 'individual')
        body['to'] = to_digits
        result = self._request('POST', self._messages_path(config['api_base']), body)
        return bool(result and result.get('messages'))

    @api.model
    def send_interactive_buttons(self, phone, body, buttons):
        if not body or not buttons:
            return False
        action_buttons = []
        for btn in buttons[:3]:
            title = (btn.get('title') or '')[:20].strip()
            btn_id = (btn.get('id') or title or 'btn')[:256]
            if not title:
                continue
            action_buttons.append({
                'type': 'reply',
                'reply': {'id': btn_id, 'title': title},
            })
        if not action_buttons:
            return False
        return self._send_message_payload(phone, {
            'type': 'interactive',
            'interactive': {
                'type': 'button',
                'body': {'text': body[:1024]},
                'action': {'buttons': action_buttons},
            },
        })

    @api.model
    def send_interactive_cta_url(self, phone, body, display_text, url):
        if not body or not url:
            return False
        label = (display_text or 'Ouvrir')[:20].strip()
        return self._send_message_payload(phone, {
            'type': 'interactive',
            'interactive': {
                'type': 'cta_url',
                'body': {'text': body[:1024]},
                'action': {
                    'name': 'cta_url',
                    'parameters': {
                        'display_text': label,
                        'url': url,
                    },
                },
            },
        })

    @api.model
    def send_location_request(self, phone, body):
        """Demande de partage de position (360dialog location_request_message)."""
        if not body:
            return False
        return self._send_message_payload(phone, {
            'type': 'interactive',
            'interactive': {
                'type': 'location_request_message',
                'body': {'text': body[:4096]},
                'action': {'name': 'send_location'},
            },
        })

    @api.model
    def send_location(self, phone, latitude, longitude, name='', address=''):
        to_digits = self._normalize_to(phone)
        if not to_digits or latitude is None or longitude is None:
            return False
        location = {
            'latitude': float(latitude),
            'longitude': float(longitude),
        }
        if name:
            location['name'] = name[:1000]
        if address:
            location['address'] = address[:1000]
        return self._send_message_payload(phone, {
            'type': 'location',
            'location': location,
        })

    @api.model
    def _build_carousel_card(self, card, index):
        """Construit une carte carousel 360dialog (cta_url ou quick_reply)."""
        header_type = (card.get('header_type') or 'image').strip().lower()
        if header_type not in ('image', 'video'):
            header_type = 'image'
        media_url = (
            card.get('media_url')
            or card.get('image_url')
            or card.get('video_url')
            or ''
        ).strip()
        if not media_url:
            return None

        button_type = (card.get('button_type') or 'cta_url').strip().lower()
        card_index = int(card.get('card_index', index))
        payload = {
            'card_index': card_index,
            'header': {
                'type': header_type,
                header_type: {'link': media_url},
            },
        }
        body_text = (card.get('body') or '').strip()
        if body_text:
            payload['body'] = {'text': body_text[:160]}

        if button_type == 'quick_reply':
            buttons = card.get('quick_reply_buttons') or []
            action_buttons = []
            for btn in buttons[:3]:
                title = (btn.get('title') or '')[:20].strip()
                btn_id = (btn.get('id') or title or 'btn')[:20]
                if not title:
                    continue
                action_buttons.append({
                    'type': 'quick_reply',
                    'quick_reply': {'id': btn_id, 'title': title},
                })
            if not action_buttons:
                return None
            payload['type'] = 'quick_reply'
            payload['action'] = {'buttons': action_buttons}
            return payload

        cta_url = (card.get('cta_url') or '').strip()
        if not cta_url:
            return None
        payload['type'] = 'cta_url'
        payload['action'] = {
            'name': 'cta_url',
            'parameters': {
                'display_text': (card.get('cta_display_text') or card.get('cta_label') or 'Ouvrir')[:20],
                'url': cta_url,
            },
        }
        return payload

    @api.model
    def send_interactive_media_carousel(self, phone, body, cards):
        """Carrousel média interactif 360dialog (2 à 10 cartes)."""
        if not body or not cards:
            return False
        api_cards = []
        for idx, card in enumerate(cards[:10]):
            built = self._build_carousel_card(card, idx)
            if built:
                api_cards.append(built)
        if len(api_cards) < 2:
            _logger.warning('WhatsApp Cloud carousel - moins de 2 cartes valides')
            return False
        return self._send_message_payload(phone, {
            'type': 'interactive',
            'interactive': {
                'type': 'carousel',
                'body': {'text': body[:1024]},
                'action': {'cards': api_cards},
            },
        })

    @api.model
    def send_image(self, phone, image_url, caption=''):
        to_digits = self._normalize_to(phone)
        if not to_digits or not image_url:
            return False

        config = self._config()
        image_payload = {'link': image_url}
        if caption:
            image_payload['caption'] = caption[:1024]

        _logger.info('WhatsApp Cloud - envoi image vers %s : %s', to_digits, image_url)
        result = self._request('POST', self._messages_path(config['api_base']), {
            'messaging_product': 'whatsapp',
            'recipient_type': 'individual',
            'to': to_digits,
            'type': 'image',
            'image': image_payload,
        })
        return bool(result and result.get('messages'))

    @api.model
    def send_messages(self, phone, messages):
        if not messages:
            return False

        import time
        sent_any = False
        for msg in messages:
            msg_type = msg.get('type', 'text')
            ok = False
            if msg_type == 'image':
                ok = self.send_image(
                    phone,
                    msg.get('image_url'),
                    caption=msg.get('caption', ''),
                )
            elif msg_type == 'interactive_buttons':
                ok = self.send_interactive_buttons(
                    phone,
                    msg.get('body', ''),
                    msg.get('buttons') or [],
                )
            elif msg_type == 'interactive_cta_url':
                ok = self.send_interactive_cta_url(
                    phone,
                    msg.get('body', ''),
                    msg.get('display_text', 'Ouvrir'),
                    msg.get('url', ''),
                )
            elif msg_type == 'location':
                ok = self.send_location(
                    phone,
                    msg.get('latitude'),
                    msg.get('longitude'),
                    name=msg.get('name', ''),
                    address=msg.get('address', ''),
                )
            elif msg_type == 'interactive_media_carousel':
                ok = self.send_interactive_media_carousel(
                    phone,
                    msg.get('body', ''),
                    msg.get('cards') or [],
                )
            elif msg_type == 'interactive_location_request':
                ok = self.send_location_request(phone, msg.get('body', ''))
            else:
                ok = self.send_text(phone, msg.get('text', ''))
            sent_any = sent_any or ok
            if len(messages) > 1:
                time.sleep(0.5)
        return sent_any

    @api.model
    def mark_read(self, message_id):
        if not message_id:
            return False
        config = self._config()
        result = self._request('POST', self._messages_path(config['api_base']), {
            'messaging_product': 'whatsapp',
            'status': 'read',
            'message_id': message_id,
        })
        return bool(result and result.get('success'))

    @api.model
    def register_webhook(self, webhook_url):
        config = self._config()
        if not config.get('api_key'):
            _logger.error('WhatsApp Cloud - clé API absente pour enregistrement webhook')
            return False
        result = self._request(
            'POST',
            '/v1/configs/webhook',
            {'url': webhook_url},
            api_base=config['api_base'],
            api_key=config['api_key'],
        )
        return bool(result)