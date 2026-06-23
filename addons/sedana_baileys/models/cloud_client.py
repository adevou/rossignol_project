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

        enabled = param('cloud_enabled', 'WHATSAPP_CLOUD_ENABLED', 'false').lower() in (
            '1', 'true', 'yes',
        )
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
        """Sandbox : /v1/messages — production waba-v2 : /messages."""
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
            _logger.warning('WhatsApp Cloud API — clé absente')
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
            log('WhatsApp Cloud HTTP %s — %s', exc.code, error_body)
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
    def send_messages(self, phone, messages):
        if not messages:
            return False

        sent_any = False
        for msg in messages:
            if msg.get('type', 'text') != 'text':
                _logger.warning('WhatsApp Cloud — type non supporté : %s', msg.get('type'))
                continue
            ok = self.send_text(phone, msg.get('text', ''))
            sent_any = sent_any or ok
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
            _logger.error('WhatsApp Cloud — clé API absente pour enregistrement webhook')
            return False
        result = self._request(
            'POST',
            '/v1/configs/webhook',
            {'url': webhook_url},
            api_base=config['api_base'],
            api_key=config['api_key'],
        )
        return bool(result)