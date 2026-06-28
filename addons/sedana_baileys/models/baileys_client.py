# -*- coding: utf-8 -*-
import json
import logging
import os
import time
import urllib.error
import urllib.request

from odoo import api, models

_logger = logging.getLogger(__name__)

PARAM_PREFIX = 'sedana_baileys.'


class BaileysClient(models.AbstractModel):
    _name = 'sedana.baileys.client'
    _description = 'Client HTTP vers le service Baileys'

    @api.model
    def _is_local_url(self, url):
        u = (url or '').lower()
        return 'localhost' in u or '127.0.0.1' in u

    @api.model
    def _resolve_public_url(self, icp_key, env_key, default=''):
        """Priorité : variable d'environnement > ir.config (si pas localhost) > défaut."""
        env_val = (os.environ.get(env_key) or '').strip().rstrip('/')
        icp_val = (self.env['ir.config_parameter'].sudo().get_param(icp_key) or '').strip().rstrip('/')
        if env_val:
            return env_val
        if icp_val and not self._is_local_url(icp_val):
            return icp_val
        if icp_val:
            return icp_val
        return (default or '').rstrip('/')

    @api.model
    def _sync_public_urls_from_env(self):
        """Met à jour les URLs localhost en base (une fois par version)."""
        ICP = self.env['ir.config_parameter'].sudo()
        flag = 'sedana_baileys.urls_sync_v3'
        if ICP.get_param(flag):
            return
        from odoo.addons.sedana_baileys.hooks import URL_SYNC, _is_local

        for key, env_key, fallback in URL_SYNC:
            icp_key = f'{PARAM_PREFIX}{key}'
            current = (ICP.get_param(icp_key) or '').strip()
            env_val = (os.environ.get(env_key) or '').strip().rstrip('/')
            target = env_val or fallback
            if _is_local(current) or not current:
                ICP.set_param(icp_key, target)
        ICP.set_param(flag, '1')

    @api.model
    def _config(self):
        self._sync_public_urls_from_env()
        ICP = self.env['ir.config_parameter'].sudo()

        def _hub_tenant_code():
            icp_val = (ICP.get_param(f'{PARAM_PREFIX}hub_tenant_code') or '').strip().upper()
            env_val = (os.environ.get('WA_HUB_TENANT_CODE') or '').strip().upper()
            for candidate in (icp_val, env_val, 'ROSSIGNOL'):
                if candidate and not candidate.isdigit():
                    return candidate
            return icp_val or env_val or 'ROSSIGNOL'

        def param(key, env_key=None, default=''):
            if env_key and key in ('booking_url', 'payment_url', 'odoo_public_url', 'hub_api_url'):
                return self._resolve_public_url(f'{PARAM_PREFIX}{key}', env_key, default)
            value = ICP.get_param(f'{PARAM_PREFIX}{key}')
            if value:
                return value
            if env_key:
                return os.environ.get(env_key, default)
            return default

        booking_url = param(
            'booking_url', 'BOOKING_PUBLIC_URL', 'https://rossignol.sedana.cc/reservation',
        )
        payment_url = param('payment_url', 'BOOKING_PAYMENT_URL', '')
        if not payment_url:
            payment_url = booking_url.replace('/reservation', '/paiement')

        provider = param('whatsapp_provider', 'WHATSAPP_PROVIDER', 'baileys')
        if provider not in ('wa_hub', 'cloud_360', 'baileys'):
            provider = 'baileys'

        return {
            'enabled': param('enabled', 'BAILEYS_ENABLED', 'false').lower() in ('1', 'true', 'yes'),
            'whatsapp_provider': provider,
            'service_url': param('service_url', 'BAILEYS_SERVICE_URL', 'http://baileys:3002').rstrip('/'),
            'api_key': param('api_key', 'BAILEYS_API_KEY', 'change-me-baileys-key'),
            'otp_required': param('otp_required', 'BOOKING_OTP_REQUIRED', 'true').lower() in ('1', 'true', 'yes'),
            'booking_url': booking_url,
            'payment_url': payment_url,
            'odoo_public_url': param(
                'odoo_public_url', 'ODOO_PUBLIC_URL', 'https://api-rossignol.sedana.cc',
            ),
            'hub_api_url': param(
                'hub_api_url', 'WA_HUB_API_URL', 'https://wa-api.sedana.cc',
            ).rstrip('/'),
            'hub_tenant_code': _hub_tenant_code(),
            'plus_otp_subscribed': param(
                'plus_otp_subscribed', 'PLUS_OTP_SUBSCRIBED', 'false',
            ).lower() in ('1', 'true', 'yes'),
            'plus_otp_web_url': param('plus_otp_web_url', 'PLUS_OTP_WEB_URL', '').rstrip('/'),
            'plus_payment_mode': param('plus_payment_mode', 'PLUS_PAYMENT_MODE', 'client'),
            'plus_payment_managed_by_hub': param(
                'plus_payment_managed_by_hub', 'PLUS_PAYMENT_MANAGED_BY_HUB', 'false',
            ).lower() in ('1', 'true', 'yes'),
            'plus_payment_web_url': param(
                'plus_payment_web_url', 'PLUS_PAYMENT_WEB_URL', '',
            ).rstrip('/'),
            'plus_vtc_subscribed': param(
                'plus_vtc_subscribed', 'PLUS_VTC_SUBSCRIBED', 'false',
            ).lower() in ('1', 'true', 'yes'),
            'plus_vtc_whatsapp': param('plus_vtc_whatsapp', 'PLUS_VTC_WHATSAPP', ''),
            'plus_vtc_provider': param('plus_vtc_provider', 'PLUS_VTC_PROVIDER', 'WWVTC'),
            'enforce_consent': param(
                'enforce_consent', 'WHATSAPP_ENFORCE_CONSENT', 'true',
            ).lower() in ('1', 'true', 'yes'),
            'cloud_api_key': param('cloud_api_key', 'WHATSAPP_CLOUD_API_KEY', ''),
            'cloud_api_base': param(
                'cloud_api_base', 'WHATSAPP_CLOUD_API_BASE', 'https://waba-v2.360dialog.io',
            ).rstrip('/'),
            'cloud_verify_token': param(
                'cloud_verify_token', 'WHATSAPP_CLOUD_VERIFY_TOKEN', 'rossignol-cloud',
            ),
            'proactive_messages': param(
                'proactive_messages', 'WHATSAPP_PROACTIVE_MESSAGES', 'false',
            ).lower() in ('1', 'true', 'yes'),
        }

    @api.model
    def proactive_messages_enabled(self):
        return bool(self._config().get('proactive_messages'))

    @api.model
    def get_whatsapp_provider(self):
        return self._config().get('whatsapp_provider') or 'baileys'

    @api.model
    def is_provider(self, name):
        return self.get_whatsapp_provider() == name

    @api.model
    def _request(self, method, path, payload=None):
        config = self._config()
        if not config['enabled']:
            _logger.info('Baileys désactivé')
            return None

        url = f"{config['service_url']}{path}"
        data = json.dumps(payload or {}).encode('utf-8') if payload is not None else None
        headers = {
            'Content-Type': 'application/json',
            'Accept': 'application/json',
            'X-API-Key': config['api_key'],
        }
        req = urllib.request.Request(url, data=data, method=method, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=30) as response:
                body = response.read().decode('utf-8')
                return json.loads(body) if body else {}
        except urllib.error.HTTPError as exc:
            error_body = exc.read().decode('utf-8', errors='replace')
            _logger.error('Baileys HTTP %s - %s', exc.code, error_body)
            try:
                return json.loads(error_body)
            except json.JSONDecodeError:
                return {'success': False, 'error': error_body}
        except Exception as exc:
            _logger.exception('Baileys erreur réseau : %s', exc)
        return None

    @api.model
    def _request_raw(self, service_url, api_key, method, path, payload=None):
        url = f"{service_url.rstrip('/')}{path}"
        data = json.dumps(payload or {}).encode('utf-8') if payload is not None else None
        headers = {
            'Content-Type': 'application/json',
            'Accept': 'application/json',
            'X-API-Key': api_key or '',
        }
        req = urllib.request.Request(url, data=data, method=method, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=15) as response:
                body = response.read().decode('utf-8')
                return json.loads(body) if body else {}
        except urllib.error.HTTPError as exc:
            error_body = exc.read().decode('utf-8', errors='replace')
            _logger.error('Baileys HTTP %s - %s', exc.code, error_body)
            try:
                parsed = json.loads(error_body)
            except json.JSONDecodeError:
                parsed = {'success': False, 'error': error_body}
            parsed.setdefault('success', False)
            return parsed
        except Exception as exc:
            _logger.exception('Baileys erreur réseau : %s', exc)
            return {'success': False, 'error': str(exc)}

    @api.model
    def probe_status(self, service_url=None, api_key=None):
        config = self._config()
        return self._request_raw(
            service_url or config['service_url'],
            api_key if api_key is not None else config['api_key'],
            'GET',
            '/status',
        )

    @api.model
    def probe_qr(self, service_url=None, api_key=None):
        config = self._config()
        result = self._request_raw(
            service_url or config['service_url'],
            api_key if api_key is not None else config['api_key'],
            'GET',
            '/qr',
        )
        if result and result.get('success'):
            return result
        return result or {'success': False}

    @api.model
    def probe_pairing_code(self, service_url=None, api_key=None):
        config = self._config()
        return self._request_raw(
            service_url or config['service_url'],
            api_key if api_key is not None else config['api_key'],
            'GET',
            '/pairing-code',
        )

    @api.model
    def request_pairing_code(self, phone, service_url=None, api_key=None):
        config = self._config()
        return self._request_raw(
            service_url or config['service_url'],
            api_key if api_key is not None else config['api_key'],
            'POST',
            '/pairing-code',
            {'phone': phone},
        )

    @api.model
    def reset_session(self, service_url=None, api_key=None):
        config = self._config()
        return self._request_raw(
            service_url or config['service_url'],
            api_key if api_key is not None else config['api_key'],
            'POST',
            '/logout',
            {},
        )

    @api.model
    def restart_qr_mode(self, service_url=None, api_key=None):
        config = self._config()
        return self._request_raw(
            service_url or config['service_url'],
            api_key if api_key is not None else config['api_key'],
            'POST',
            '/qr/restart',
            {},
        )

    @api.model
    def get_status(self):
        return self._request('GET', '/status') or {'connected': False}

    @api.model
    def _outbound_payload(self, phone=None, jid=None, **extra):
        payload = dict(extra)
        if jid:
            payload['jid'] = jid
        if phone:
            payload['phone'] = self.env['sedana.otp.verification'].normalize_phone(phone)
        return payload

    @api.model
    def send_text(self, phone, text, jid=None):
        result = self._request('POST', '/send', self._outbound_payload(
            phone=phone, jid=jid, text=text,
        ))
        return result and result.get('success', False)

    @api.model
    def send_image(self, phone, image_url=None, image_base64=None, caption='', jid=None):
        payload = self._outbound_payload(phone=phone, jid=jid, caption=caption or '')
        if image_url:
            payload['image_url'] = image_url
        elif image_base64:
            payload['image_base64'] = image_base64
        else:
            return False

        result = self._request('POST', '/send-media', payload)
        return result and result.get('success', False)

    @api.model
    def send_messages(self, phone, messages, jid=None):
        """Envoie une liste de messages (texte et/ou images) avec petit délai entre chaque."""
        if not messages:
            return False

        sent_any = False
        for msg in messages:
            msg_type = msg.get('type', 'text')
            ok = False
            if msg_type == 'image':
                ok = self.send_image(
                    phone,
                    image_url=msg.get('image_url'),
                    image_base64=msg.get('image_base64'),
                    caption=msg.get('caption', ''),
                    jid=jid,
                )
            else:
                ok = self.send_text(phone, msg.get('text', ''), jid=jid)
            sent_any = sent_any or ok
            if len(messages) > 1:
                time.sleep(0.4)
        return sent_any