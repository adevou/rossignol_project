# -*- coding: utf-8 -*-
import urllib.error
import urllib.request

from odoo import api, fields, models
from odoo.exceptions import UserError


class WhatsAppTenant(models.Model):
    _name = 'sedana.whatsapp.tenant'
    _description = 'Établissement WhatsApp (multi-client)'
    _order = 'sequence, code'

    code = fields.Char(string='Code', required=True, index=True, help='Ex. ROSSIGNOL')
    name = fields.Char(string='Nom affiché', required=True)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    booking_url = fields.Char(string='URL réservation')
    payment_url = fields.Char(string='URL paiement')
    backend_url = fields.Char(
        string='URL backend',
        help='Base API client (ex. https://api-rossignol.sedana.cc). Vide = bot local.',
    )
    backend_api_key = fields.Char(string='Clé API backend')
    backend_last_check = fields.Datetime(string='Dernier test backend', readonly=True)
    backend_last_status = fields.Selection(
        [('ok', 'OK'), ('error', 'Erreur'), ('unknown', 'Non testé')],
        string='Statut backend',
        default='unknown',
        readonly=True,
    )

    _sql_constraints = [
        ('code_unique', 'unique(code)', 'Le code établissement doit être unique.'),
    ]

    @api.model
    def normalize_code(self, code):
        return (code or '').strip().upper()

    @api.model
    def get_by_code(self, code):
        normalized = self.normalize_code(code)
        if not normalized:
            return self.browse()
        return self.sudo().search([
            ('code', '=', normalized),
            ('active', '=', True),
        ], limit=1)

    @api.model
    def parse_prefix(self, body):
        """Extrait ROSSIGNOL de « ROSSIGNOL MENU » → (tenant, reste)."""
        text = (body or '').strip()
        if not text:
            return self.browse(), ''
        parts = text.split(maxsplit=1)
        tenant = self.get_by_code(parts[0])
        if tenant:
            remainder = parts[1].strip() if len(parts) > 1 else ''
            return tenant, remainder
        return self.browse(), text

    def action_test_backend(self):
        self.ensure_one()
        if not self.backend_url:
            raise UserError('Renseignez une URL backend avant de tester.')
        url = f"{self.backend_url.rstrip('/')}/api/v1/health"
        status = 'error'
        detail = ''
        try:
            req = urllib.request.Request(url, method='GET')
            with urllib.request.urlopen(req, timeout=15) as resp:
                detail = resp.read().decode('utf-8')[:500]
                status = 'ok' if resp.status == 200 else 'error'
        except urllib.error.HTTPError as exc:
            detail = f'HTTP {exc.code}'
        except Exception as exc:
            detail = str(exc)
        self.write({
            'backend_last_check': fields.Datetime.now(),
            'backend_last_status': status,
        })
        if status != 'ok':
            raise UserError(f'Backend injoignable : {detail}')
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'Backend OK',
                'message': f'{self.code} répond correctement.',
                'type': 'success',
                'sticky': False,
            },
        }

    def action_generate_api_key(self):
        self.ensure_one()
        import secrets
        key = secrets.token_urlsafe(32)
        self.write({'backend_api_key': key})
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'Clé générée',
                'message': 'Copiez la clé API backend depuis le formulaire.',
                'type': 'warning',
                'sticky': True,
            },
        }