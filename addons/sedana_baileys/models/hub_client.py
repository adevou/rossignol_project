# -*- coding: utf-8 -*-
import json
import logging

from odoo import api, models

from .http_utils import http_request

_logger = logging.getLogger(__name__)


class WhatsAppHubClient(models.AbstractModel):
    _name = 'sedana.whatsapp.hub.client'
    _description = 'Client HTTP vers wa-hub-sedana (envoi sortant fédéré)'

    @api.model
    def _credentials(self):
        cfg = self.env['sedana.baileys.client']._config()
        client = self.env['sedana.whatsapp.client'].sudo().get_local()
        api_key = client.get_hub_outbound_api_key() if client else ''
        return {
            'base_url': (cfg.get('hub_api_url') or '').rstrip('/'),
            'tenant_code': (cfg.get('hub_tenant_code') or '').strip(),
            'api_key': api_key,
        }

    @api.model
    def _post_outbound(self, payload):
        creds = self._credentials()
        if not creds['base_url'] or not creds['api_key']:
            _logger.warning('Hub outbound - URL ou clé API manquante')
            return False

        url = f"{creds['base_url']}/api/v1/whatsapp/outbound"
        headers = {
            'X-API-Key': creds['api_key'],
            'X-Tenant-Code': creds['tenant_code'],
        }
        code, body = http_request(url, method='POST', payload=payload, headers=headers)
        try:
            data = json.loads(body or '{}')
        except json.JSONDecodeError:
            data = {}
        if code == 200 and data.get('success'):
            return True
        err = (data.get('error') or {}).get('message') or body[:300]
        _logger.error('Hub outbound HTTP %s - %s', code, err)
        return False

    @api.model
    def send_text(self, phone, text):
        if not phone or not text:
            return False
        return self._post_outbound({
            'phone': phone,
            'text': text,
            'tenant_code': self._credentials()['tenant_code'],
        })

    @api.model
    def send_image(self, phone, image_url=None, caption=''):
        if not phone or not image_url:
            return False
        return self._post_outbound({
            'phone': phone,
            'image_url': image_url,
            'caption': caption or '',
            'tenant_code': self._credentials()['tenant_code'],
        })

    @api.model
    def send_messages(self, phone, messages):
        if not phone or not messages:
            return False
        return self._post_outbound({
            'phone': phone,
            'messages': messages,
            'tenant_code': self._credentials()['tenant_code'],
        })

    @api.model
    def _get_json(self, path):
        data, _code, _message = self._get_json_detail(path)
        return data

    @api.model
    def _get_json_detail(self, path):
        """GET JSON hub - retourne (data, code_erreur, message)."""
        creds = self._credentials()
        if not creds['base_url']:
            return None, 'missing_config', 'URL API WA Hub manquante.'
        if not creds['api_key']:
            return None, 'missing_key', (
                'Aucune clé API hub active - exécutez ./scripts/sync-rossignol-hub-key.sh.'
            )
        if not creds['tenant_code']:
            return None, 'missing_tenant', 'Code client hub manquant.'

        url = f"{creds['base_url']}{path}"
        headers = {
            'X-API-Key': creds['api_key'],
            'X-Tenant-Code': creds['tenant_code'],
        }
        code, body = http_request(url, method='GET', headers=headers)
        try:
            data = json.loads(body or '{}')
        except json.JSONDecodeError:
            data = {}

        if code == 200 and data.get('success'):
            return data.get('data') or {}, None, None

        err = (data.get('error') or {}) if isinstance(data.get('error'), dict) else {}
        message = (
            err.get('message')
            or (data.get('error') if isinstance(data.get('error'), str) else None)
            or (body or '')[:300]
            or f'HTTP {code}'
        )
        if code == 401:
            return None, 'unauthorized', (
                f'Clé API ou code tenant refusé par le hub ({creds["tenant_code"]}). '
                'Synchronisez les clés avec ./scripts/sync-rossignol-hub-key.sh.'
            )
        if code >= 500 or code == 0:
            return None, 'hub_unavailable', f'Hub injoignable - {message}'
        _logger.warning('Hub GET %s - HTTP %s - %s', path, code, message)
        return None, 'hub_error', message

    @api.model
    def fetch_messaging_window(self, phone):
        """Consulte la fenêtre service 24 h hub pour un numéro (garde-fou Cloud API)."""
        from urllib.parse import quote
        normalized = quote((phone or '').strip(), safe='+')
        data, err_code, err_msg = self._get_json_detail(
            f'/api/v1/whatsapp/messaging-window?phone={normalized}',
        )
        result = {
            'window_open': False,
            'requires_template': True,
            'error_code': err_code,
            'error': err_msg,
        }
        if data:
            result.update(data)
            result['error_code'] = None
            result['error'] = None
        return result

    @api.model
    def fetch_plus_otp_subscription(self):
        """Synchronise l'abonnement OTP PLUS depuis wa-hub-sedana."""
        data, err_code, err_msg = self._get_json_detail('/api/v1/plus/otp/subscription')
        result = {
            'subscribed': False,
            'error_code': err_code,
            'error': err_msg,
        }
        if not data:
            if err_code in ('unauthorized', 'missing_key', 'missing_tenant', 'missing_config'):
                ICP = self.env['ir.config_parameter'].sudo()
                ICP.set_param('sedana_baileys.plus_otp_subscribed', 'false')
            return result

        ICP = self.env['ir.config_parameter'].sudo()
        subscribed = bool(data.get('subscribed'))
        ICP.set_param('sedana_baileys.plus_otp_subscribed', 'true' if subscribed else 'false')
        web_base = (data.get('web_base_url') or '').strip().rstrip('/')
        if web_base:
            ICP.set_param('sedana_baileys.plus_otp_web_url', web_base)
        result['subscribed'] = subscribed
        result['web_base_url'] = web_base
        if not subscribed:
            result['error_code'] = 'not_subscribed'
            result['error'] = (
                'Le tenant n\'est pas abonné à OTP PLUS sur le hub - '
                'activez l\'abonnement sur wa-api.sedana.cc.'
            )
        return result

    @api.model
    def fetch_plus_payment_subscription(self):
        """Synchronise le mode paiement PLUS depuis wa-hub-sedana."""
        data, err_code, err_msg = self._get_json_detail('/api/v1/plus/payment/subscription')
        result = {
            'mode': 'client',
            'managed_by_hub': False,
            'error_code': err_code,
            'error': err_msg,
        }
        if not data:
            return result

        ICP = self.env['ir.config_parameter'].sudo()
        mode = (data.get('mode') or 'client').strip().lower()
        if mode not in ('client', 'hub'):
            mode = 'client'
        managed = bool(data.get('managed_by_hub'))
        ICP.set_param('sedana_baileys.plus_payment_mode', mode)
        ICP.set_param(
            'sedana_baileys.plus_payment_managed_by_hub',
            'true' if managed else 'false',
        )
        web_base = (data.get('web_base_url') or '').strip().rstrip('/')
        if web_base:
            ICP.set_param('sedana_baileys.plus_payment_web_url', web_base)

        client = self.env['sedana.whatsapp.client'].sudo().get_local()
        if client:
            client_vals = {}
            payment_url = (data.get('client_payment_url') or '').strip().rstrip('/')
            if not payment_url:
                payment_base = (data.get('client_payment_base') or '').strip().rstrip('/')
                if payment_base:
                    payment_url = payment_base
                    if '/paiement' not in payment_url and '/payment' not in payment_url:
                        payment_url = f'{payment_url}/paiement'
            if payment_url:
                client_vals['payment_url'] = payment_url
                ICP.set_param('sedana_baileys.payment_url', payment_url)
            booking_url = (data.get('client_booking_url') or '').strip().rstrip('/')
            if booking_url:
                client_vals['booking_url'] = booking_url
                ICP.set_param('sedana_baileys.booking_url', booking_url)
            if client_vals:
                client.write(client_vals)

        result.update({
            'mode': mode,
            'managed_by_hub': managed,
            'web_base_url': web_base,
            'paygate_via_hub': bool(data.get('paygate_via_hub')),
            'error_code': None,
            'error': None,
        })
        return result

    @api.model
    def fetch_consent_status(self, phone, channel='cloud'):
        """État consentement CGU depuis wa-hub-sedana."""
        from urllib.parse import quote
        normalized = quote((phone or '').strip(), safe='+')
        ch = quote((channel or 'cloud').strip(), safe='')
        data, err_code, err_msg = self._get_json_detail(
            f'/api/v1/whatsapp/consent/status?phone={normalized}&channel={ch}',
        )
        result = {
            'enforce': True,
            'accepted': False,
            'state': 'pending',
            'consent_url': '',
            'masked_phone': '',
            'error_code': err_code,
            'error': err_msg,
        }
        if not data:
            return result

        ICP = self.env['ir.config_parameter'].sudo()
        if 'enforce' in data:
            ICP.set_param(
                'sedana_baileys.enforce_consent',
                'true' if data.get('enforce') else 'false',
            )
        result.update({
            'enforce': bool(data.get('enforce', True)),
            'accepted': bool(data.get('accepted')),
            'state': data.get('state') or 'pending',
            'consent_url': data.get('consent_url') or '',
            'masked_phone': data.get('masked_phone') or '',
            'terms_version': data.get('terms_version') or '',
            'error_code': None,
            'error': None,
        })
        return result

    @api.model
    def consent_opt_out(self, phone):
        creds = self._credentials()
        if not creds['base_url'] or not creds['api_key']:
            return False
        url = f"{creds['base_url']}/api/v1/whatsapp/consent/opt-out"
        headers = {
            'X-API-Key': creds['api_key'],
            'X-Tenant-Code': creds['tenant_code'],
            'Content-Type': 'application/json',
        }
        code, body = http_request(
            url, method='POST', payload={'phone': phone}, headers=headers,
        )
        try:
            data = json.loads(body or '{}')
        except json.JSONDecodeError:
            data = {}
        return code == 200 and data.get('success')

    @api.model
    def fetch_plus_vtc_subscription(self):
        """Synchronise l'abonnement VTC PLUS (WWVTC) depuis wa-hub-sedana."""
        data, err_code, err_msg = self._get_json_detail('/api/v1/plus/vtc/subscription')
        result = {
            'subscribed': False,
            'error_code': err_code,
            'error': err_msg,
        }
        if not data:
            if err_code in ('unauthorized', 'missing_key', 'missing_tenant', 'missing_config'):
                ICP = self.env['ir.config_parameter'].sudo()
                ICP.set_param('sedana_baileys.plus_vtc_subscribed', 'false')
            return result

        ICP = self.env['ir.config_parameter'].sudo()
        subscribed = bool(data.get('subscribed'))
        ICP.set_param('sedana_baileys.plus_vtc_subscribed', 'true' if subscribed else 'false')
        whatsapp = (data.get('whatsapp') or '').strip()
        if whatsapp:
            ICP.set_param('sedana_baileys.plus_vtc_whatsapp', whatsapp)
        provider = (data.get('provider') or 'WWVTC').strip()
        ICP.set_param('sedana_baileys.plus_vtc_provider', provider)
        result.update({
            'subscribed': subscribed,
            'whatsapp': whatsapp,
            'provider': provider,
            'contact_url': data.get('contact_url') or '',
            'error_code': None,
            'error': None,
        })
        if not subscribed:
            result['error_code'] = 'not_subscribed'
            result['error'] = (
                'Le tenant n\'est pas abonné au service VTC PLUS (WWVTC) sur le hub.'
            )
        elif not whatsapp:
            result['error_code'] = 'missing_contact'
            result['error'] = (
                'WWVTC : numéro WhatsApp non configuré sur le hub '
                '(Configuration hub → WWVTC).'
            )
        return result