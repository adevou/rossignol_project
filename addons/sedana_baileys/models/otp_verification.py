# -*- coding: utf-8 -*-
import base64
import hashlib
import hmac
import os
import re
import secrets
import time
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import ValidationError

OTP_TTL_SECONDS = 600
BOOKING_TOKEN_TTL_SECONDS = 1800
MAX_ATTEMPTS = 5


class OtpVerification(models.Model):
    _name = 'sedana.otp.verification'
    _description = 'Vérification OTP (SMS / WhatsApp)'
    _order = 'create_date desc'

    phone = fields.Char(string='Téléphone', required=True, index=True)
    channel = fields.Selection([
        ('sms', 'SMS'),
        ('whatsapp', 'WhatsApp'),
    ], string='Canal', required=True)
    code_hash = fields.Char(string='Hash code', required=True)
    expires_at = fields.Datetime(string='Expire à', required=True)
    verified = fields.Boolean(string='Vérifié', default=False)
    attempt_count = fields.Integer(string='Tentatives', default=0)
    booking_token = fields.Char(string='Jeton booking', readonly=True)
    image_access_token = fields.Char(string='Jeton image OTP', index=True, copy=False)
    web_verify_token = fields.Char(string='Jeton page OTP web', index=True, copy=False)
    whatsapp_session_id = fields.Many2one(
        'sedana.whatsapp.session',
        string='Session WhatsApp',
        ondelete='set null',
        copy=False,
    )
    code_image = fields.Binary(string='Image code OTP', attachment=False, copy=False)

    @api.model
    def _secret(self):
        ICP = self.env['ir.config_parameter'].sudo()
        secret = ICP.get_param('sedana_baileys.booking_token_secret')
        if not secret:
            secret = os.environ.get('BOOKING_TOKEN_SECRET') or os.environ.get('JWT_SECRET_KEY') or 'change-me-booking'
        return secret

    @api.model
    def normalize_phone(self, phone):
        cleaned = re.sub(r'[\s\-\.]', '', phone or '')
        if cleaned.startswith('00'):
            cleaned = '+' + cleaned[2:]
        if cleaned.startswith('+'):
            return cleaned
        if cleaned.startswith('228'):
            return '+' + cleaned
        return '+228' + cleaned.lstrip('0')

    @api.model
    def _hash_code(self, code):
        return hashlib.sha256(code.encode('utf-8')).hexdigest()

    @api.model
    def _generate_code(self):
        return f'{secrets.randbelow(1_000_000):06d}'

    @api.model
    def _issue_booking_token(self, phone):
        expires_at = int(time.time()) + BOOKING_TOKEN_TTL_SECONDS
        payload = f'{phone}:{expires_at}'
        signature = hmac.new(
            self._secret().encode('utf-8'),
            payload.encode('utf-8'),
            hashlib.sha256,
        ).hexdigest()
        raw = f'{payload}:{signature}'.encode('utf-8')
        return base64.urlsafe_b64encode(raw).decode('utf-8').rstrip('='), expires_at

    @api.model
    def verify_booking_token(self, token, phone):
        if not token:
            return False
        normalized = self.normalize_phone(phone)
        try:
            padded = token + '=' * (-len(token) % 4)
            decoded = base64.urlsafe_b64decode(padded.encode('utf-8')).decode('utf-8')
            payload, signature = decoded.rsplit(':', 1)
            token_phone, expires_at_str = payload.split(':', 1)
            expires_at = int(expires_at_str)
        except (ValueError, TypeError):
            return False

        if self.normalize_phone(token_phone) != normalized:
            return False
        if expires_at < int(time.time()):
            return False

        expected_sig = hmac.new(
            self._secret().encode('utf-8'),
            payload.encode('utf-8'),
            hashlib.sha256,
        ).hexdigest()
        return hmac.compare_digest(signature, expected_sig)

    @api.model
    def is_otp_required(self):
        """OTP requis pour la réservation en ligne (site web)."""
        return self.env['sedana.baileys.client']._config().get('otp_required', True)

    @api.model
    def is_otp_required_for_whatsapp(self):
        """WhatsApp : le numéro est déjà attesté par Meta - pas de code OTP."""
        return False

    @api.model
    def issue_trusted_whatsapp_booking_token(self, phone):
        """Jeton booking pour session WA sans étape OTP."""
        normalized = self.normalize_phone(phone)
        token, _expires = self._issue_booking_token(normalized)
        return token

    @api.model
    def is_plus_otp_subscribed(self):
        cfg = self.env['sedana.baileys.client']._config()
        return bool(cfg.get('plus_otp_subscribed'))

    @api.model
    def _otp_brand(self):
        return 'plus' if self.is_plus_otp_subscribed() else 'rossignol'

    @api.model
    def _otp_service(self):
        return 'sedana_plus_otp' if self.is_plus_otp_subscribed() else 'local'

    @api.model
    def _frontend_public_base(self):
        """URL publique du frontend (page OTP in-app WhatsApp)."""
        cfg = self.env['sedana.baileys.client']._config()
        if cfg.get('plus_otp_subscribed'):
            plus_base = (cfg.get('plus_otp_web_url') or '').strip().rstrip('/')
            if plus_base:
                if plus_base.endswith('/wa/otp'):
                    return plus_base[: -len('/wa/otp')]
                return plus_base

        booking_url = (cfg.get('booking_url') or '').strip().rstrip('/')
        if booking_url:
            for suffix in ('/reservation', '/reservation/whatsapp'):
                if booking_url.endswith(suffix):
                    return booking_url[: -len(suffix)]
            return booking_url
        return (
            os.environ.get('PUBLIC_FRONTEND_URL')
            or os.environ.get('BOOKING_PUBLIC_URL', '').replace('/reservation', '')
            or 'https://rossignol.sedana.cc'
        ).rstrip('/')

    @api.model
    def _wa_return_url(self):
        ICP = self.env['ir.config_parameter'].sudo()
        phone = (
            ICP.get_param('sedana_baileys.whatsapp_phone', '')
            or os.environ.get('WHATSAPP_PHONE', '+22870422148')
        )
        digits = re.sub(r'\D', '', phone or '')
        if digits.startswith('00'):
            digits = digits[2:]
        if not digits:
            return ''
        return f'https://wa.me/{digits}'

    @api.model
    def _mask_phone(self, phone):
        normalized = self.normalize_phone(phone)
        digits = re.sub(r'\D', '', normalized)
        if len(digits) < 4:
            return normalized
        return f'+{digits[:-4]} ** ** {digits[-2:]}'

    @api.model
    def _tenant_label(self, record):
        session = record.whatsapp_session_id
        if session and session.tenant_code:
            client = self.env['sedana.whatsapp.client'].sudo().get_by_code(session.tenant_code)
            if client:
                return client.name
        local = self.env['sedana.whatsapp.client'].sudo().get_local()
        return local.name if local else 'Rossignol Karaoké'

    def _otp_tenant_code(self):
        self.ensure_one()
        session = self.whatsapp_session_id
        if session and session.tenant_code:
            return (session.tenant_code or '').strip().upper()
        local = self.env['sedana.whatsapp.client'].sudo().get_local()
        return (local.code or 'ROSSIGNOL').strip().upper() if local else 'ROSSIGNOL'

    def _wa_otp_web_url(self):
        self.ensure_one()
        if not self.web_verify_token:
            return None
        tenant = self._otp_tenant_code()
        return (
            f"{self._frontend_public_base()}/wa/otp"
            f"?t={self.web_verify_token}&tenant={tenant}"
        )

    @api.model
    def _otp_image_public_base(self):
        ICP = self.env['ir.config_parameter'].sudo()
        for key in ('sedana_baileys.odoo_public_url', 'web.base.url'):
            val = (ICP.get_param(key) or '').strip().rstrip('/')
            if val and 'localhost' not in val and '127.0.0.1' not in val and 'web:8069' not in val:
                return val
        return (
            os.environ.get('ODOO_PUBLIC_URL')
            or os.environ.get('PUBLIC_API_URL')
            or 'https://api-rossignol.sedana.cc'
        ).rstrip('/')

    def _otp_image_public_url(self):
        self.ensure_one()
        if not self.image_access_token:
            return None
        return f"{self._otp_image_public_base()}/api/v1/otp/card/{self.image_access_token}.png"

    @api.model
    def _otp_whatsapp_cta_body(self, tenant, code, plus=False):
        lines = []
        if plus:
            lines.extend(['✨ *SEDANA PLUS*', ''])
        lines.extend([
            f'🔐 *{tenant}*',
            '',
            f'Saisissez votre code *{code}* sur la page sécurisée.',
            '',
            f'Secours : répondez *CODE {code}*',
            'Tapez *ANNULER* pour arrêter.',
        ])
        return '\n'.join(lines)

    @api.model
    def _send_whatsapp_otp(self, phone, code, record):
        if not record.web_verify_token:
            record.web_verify_token = secrets.token_urlsafe(32)

        Outbound = self.env['sedana.whatsapp.outbound']
        tenant = self._tenant_label(record)
        web_url = record._wa_otp_web_url()
        plus = self.is_plus_otp_subscribed()

        if web_url:
            return Outbound.send_messages(phone, [{
                'type': 'interactive_cta_url',
                'body': self._otp_whatsapp_cta_body(tenant, code, plus=plus),
                'display_text': 'Ouvrir vérification',
                'url': web_url,
            }])

        return Outbound.send_text(
            phone,
            self._otp_whatsapp_cta_body(tenant, code, plus=plus),
        )

    @api.model
    def send_otp(self, phone, channel, whatsapp_session_id=None):
        normalized = self.normalize_phone(phone)
        if channel not in ('sms', 'whatsapp'):
            raise ValidationError('Moyen de réception non disponible.')

        code = self._generate_code()
        expires = fields.Datetime.now() + timedelta(seconds=OTP_TTL_SECONDS)

        self.search([
            ('phone', '=', normalized),
            ('verified', '=', False),
        ]).unlink()

        session_id = False
        if whatsapp_session_id:
            session = self.env['sedana.whatsapp.session'].browse(whatsapp_session_id).exists()
            if session:
                session_id = session.id

        record = self.create({
            'phone': normalized,
            'channel': channel,
            'code_hash': self._hash_code(code),
            'expires_at': expires,
            'web_verify_token': secrets.token_urlsafe(32),
            'whatsapp_session_id': session_id,
        })

        message = (
            f"ROSSIGNOL - Votre code de verification : {code}\n"
            f"Valide 10 minutes. Ne le partagez pas."
        )

        sent = False
        if channel == 'sms':
            sent = bool(self.env['rossignol.seed.messages'].send_sms(normalized, message))
        elif channel == 'whatsapp':
            sent = self._send_whatsapp_otp(normalized, code, record)

        if not sent:
            record.unlink()
            raise ValidationError(
                'Impossible d\'envoyer le code. Essayez l\'autre canal ou réessayez plus tard.'
            )

        payload = {
            'phone': normalized,
            'channel': channel,
            'expires_in_seconds': OTP_TTL_SECONDS,
            'otp_id': record.id,
            'brand': self._otp_brand(),
            'service': self._otp_service(),
        }
        if channel == 'whatsapp' and record.web_verify_token:
            payload['wa_otp_url'] = record._wa_otp_web_url()
        return payload

    @api.model
    def _validate_code_on_record(self, record, code):
        record.ensure_one()
        if record.verified:
            raise ValidationError('Code déjà validé')
        if record.expires_at < fields.Datetime.now():
            raise ValidationError('Code expiré - demandez un nouveau code')
        if record.attempt_count >= MAX_ATTEMPTS:
            raise ValidationError('Trop de tentatives - demandez un nouveau code')

        record.attempt_count += 1
        if record.code_hash != self._hash_code(str(code).strip()):
            raise ValidationError('Code incorrect')

        normalized = self.normalize_phone(record.phone)
        token, expires_at = self._issue_booking_token(normalized)
        record.write({
            'verified': True,
            'booking_token': token,
        })
        return normalized, token, expires_at

    @api.model
    def _complete_whatsapp_session_after_verify(self, record, booking_token):
        session = record.whatsapp_session_id
        if not session or session.state != 'awaiting_otp':
            return False
        session.store_otp_token(booking_token)
        Bot = self.env['sedana.whatsapp.bot']
        msgs = Bot._step_choose_salle(session, intro='Code validé !')
        Bot.deliver_messages(session, msgs)
        return True

    @api.model
    def get_wa_otp_context(self, web_token):
        token = (web_token or '').strip()
        if not token:
            raise ValidationError('Lien de vérification invalide')

        record = self.search([('web_verify_token', '=', token)], limit=1)
        if not record:
            raise ValidationError('Lien expiré ou invalide')

        expires_ts = int(record.expires_at.timestamp()) if record.expires_at else 0
        plus = self.is_plus_otp_subscribed()
        base = {
            'tenant_name': self._tenant_label(record),
            'phone_masked': self._mask_phone(record.phone),
            'expires_at': expires_ts,
            'attempts_remaining': max(0, MAX_ATTEMPTS - record.attempt_count),
            'brand': self._otp_brand(),
            'service': self._otp_service(),
            'plus_subscribed': plus,
            'return_to_chat': plus,
        }
        if not plus:
            base['wa_return_url'] = self._wa_return_url()
        if record.verified:
            return {**base, 'status': 'verified'}
        if record.expires_at < fields.Datetime.now():
            return {**base, 'status': 'expired'}
        if record.attempt_count >= MAX_ATTEMPTS:
            return {**base, 'status': 'locked'}
        return {**base, 'status': 'pending'}

    @api.model
    def verify_otp_web(self, web_token, code, defer_session=False):
        token = (web_token or '').strip()
        if not token or not code:
            raise ValidationError('Code requis')

        record = self.search([
            ('web_verify_token', '=', token),
            ('verified', '=', False),
        ], limit=1)
        if not record:
            raise ValidationError('Lien expiré ou invalide')

        normalized, booking_token, expires_at = self._validate_code_on_record(record, code)
        wa_advanced = False
        if not defer_session:
            wa_advanced = self._complete_whatsapp_session_after_verify(record, booking_token)

        result = {
            'phone': normalized,
            'verification_token': booking_token,
            'expires_at': expires_at,
            'whatsapp_advanced': wa_advanced,
            'return_to_chat': self.is_plus_otp_subscribed(),
        }
        if not self.is_plus_otp_subscribed():
            result['wa_return_url'] = self._wa_return_url()
        return result

    @api.model
    def complete_hub_verified_webhook(self, payload):
        """Callback hub SEDANA PLUS - finalise la session WhatsApp après OTP web."""
        web_token = (payload.get('web_token') or '').strip()
        verification_token = (payload.get('verification_token') or '').strip()
        if not web_token or not verification_token:
            raise ValidationError('Payload webhook incomplet')

        record = self.search([
            ('web_verify_token', '=', web_token),
            ('verified', '=', True),
        ], limit=1)
        if not record:
            raise ValidationError('OTP introuvable ou non vérifié')

        if record.booking_token != verification_token:
            raise ValidationError('Jeton de vérification invalide')

        wa_advanced = self._complete_whatsapp_session_after_verify(record, verification_token)
        return {
            'phone': record.phone,
            'verification_token': verification_token,
            'whatsapp_advanced': wa_advanced,
            'return_to_chat': True,
        }

    @api.model
    def verify_otp(self, phone, code):
        normalized = self.normalize_phone(phone)
        record = self.search([
            ('phone', '=', normalized),
            ('verified', '=', False),
        ], order='create_date desc', limit=1)

        if not record:
            raise ValidationError('Aucun code en attente pour ce numéro')

        normalized, booking_token, expires_at = self._validate_code_on_record(record, code)

        return {
            'phone': normalized,
            'verification_token': booking_token,
            'expires_at': expires_at,
        }