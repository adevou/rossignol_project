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
        return self.env['sedana.baileys.client']._config().get('otp_required', True)

    @api.model
    def send_otp(self, phone, channel):
        normalized = self.normalize_phone(phone)
        if channel not in ('sms', 'whatsapp'):
            raise ValidationError('Moyen de réception non disponible.')

        code = self._generate_code()
        expires = fields.Datetime.now() + timedelta(seconds=OTP_TTL_SECONDS)

        self.search([
            ('phone', '=', normalized),
            ('verified', '=', False),
        ]).unlink()

        record = self.create({
            'phone': normalized,
            'channel': channel,
            'code_hash': self._hash_code(code),
            'expires_at': expires,
        })

        message = (
            f"ROSSIGNOL — Votre code de verification : {code}\n"
            f"Valide 10 minutes. Ne le partagez pas."
        )

        sent = False
        if channel == 'sms':
            sent = bool(self.env['rossignol.seed.messages'].send_sms(normalized, message))
        elif channel == 'whatsapp':
            sent = self.env['sedana.whatsapp.outbound'].send_text(normalized, message)

        if not sent:
            record.unlink()
            raise ValidationError(
                'Impossible d\'envoyer le code. Essayez l\'autre canal ou réessayez plus tard.'
            )

        return {
            'phone': normalized,
            'channel': channel,
            'expires_in_seconds': OTP_TTL_SECONDS,
            'otp_id': record.id,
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

        if record.expires_at < fields.Datetime.now():
            raise ValidationError('Code expiré — demandez un nouveau code')

        if record.attempt_count >= MAX_ATTEMPTS:
            raise ValidationError('Trop de tentatives — demandez un nouveau code')

        record.attempt_count += 1

        if record.code_hash != self._hash_code(str(code).strip()):
            raise ValidationError('Code incorrect')

        token, expires_at = self._issue_booking_token(normalized)
        record.write({
            'verified': True,
            'booking_token': token,
        })

        return {
            'phone': normalized,
            'verification_token': token,
            'expires_at': expires_at,
        }