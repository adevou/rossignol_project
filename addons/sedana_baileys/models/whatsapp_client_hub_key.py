# -*- coding: utf-8 -*-
from odoo import api, fields, models


class WhatsAppClientHubApiKey(models.Model):
    _name = 'sedana.whatsapp.client.hub_api_key'
    _description = 'Clé API hub autorisée (fédération WA)'
    _order = 'client_id, is_primary desc, id desc'

    client_id = fields.Many2one(
        'sedana.whatsapp.client',
        string='Client',
        required=True,
        ondelete='cascade',
        index=True,
    )
    name = fields.Char(string='Libellé', required=True, default='Clé hub')
    api_key = fields.Char(string='Clé', required=True, index=True)
    key_prefix = fields.Char(string='Préfixe', compute='_compute_key_prefix', store=True)
    active = fields.Boolean(default=True)
    is_primary = fields.Boolean(string='Principale', default=False)
    hub_key_id = fields.Integer(
        string='ID clé hub',
        help='Identifiant de sedana.whatsapp.tenant.api_key sur wa-hub-sedana.',
    )
    synced_at = fields.Datetime(string='Synchronisée le', readonly=True)

    _sql_constraints = [
        (
            'client_hub_api_key_unique',
            'unique(client_id, api_key)',
            'Cette clé hub existe déjà pour ce client.',
        ),
    ]

    @api.depends('api_key')
    def _compute_key_prefix(self):
        for rec in self:
            key = rec.api_key or ''
            rec.key_prefix = f'{key[:8]}…{key[-4:]}' if len(key) > 12 else key