# -*- coding: utf-8 -*-
import os

from odoo import api, fields, models

PARAM_PREFIX = 'sedana_baileys.'
LOCAL_CODE = 'ROSSIGNOL'


class WhatsAppClient(models.Model):
    _name = 'sedana.whatsapp.client'
    _description = 'Identité client locale (catalogue géré sur wa-hub-sedana)'
    _rec_name = 'name'

    code = fields.Char(string='Code', required=True, index=True, default=LOCAL_CODE)
    name = fields.Char(string='Nom affiché', required=True)
    active = fields.Boolean(default=True)
    booking_url = fields.Char(string='URL réservation')
    payment_url = fields.Char(string='URL paiement')
    venue_latitude = fields.Float(
        string='Latitude (WhatsApp location)',
        digits=(10, 7),
        help='Coordonnée pour le message type location 360dialog.',
    )
    venue_longitude = fields.Float(
        string='Longitude (WhatsApp location)',
        digits=(10, 7),
    )
    venue_address = fields.Char(
        string='Adresse affichée',
        help='Texte sous la carte WhatsApp (champ address requis par Meta).',
    )
    venue_maps_url = fields.Char(
        string='Lien itinéraire (Google Maps)',
        help='URL optionnelle envoyée en texte après la localisation.',
    )
    hub_api_key = fields.Char(
        string='Clé API hub (legacy)',
        help='Synchronisée depuis la clé principale. Préférez hub_api_key_ids.',
    )
    hub_api_key_ids = fields.One2many(
        'sedana.whatsapp.client.hub_api_key',
        'client_id',
        string='Clés API hub',
    )

    _sql_constraints = [
        ('code_unique', 'unique(code)', 'Le code client doit être unique.'),
    ]

    @api.model
    def _default_maps_url(self, latitude, longitude):
        try:
            lat, lng = float(latitude), float(longitude)
        except (TypeError, ValueError):
            return ''
        if not lat or not lng:
            return ''
        return f'https://www.google.com/maps/dir/?api=1&destination={lat},{lng}'

    @api.model
    def _apply_venue_defaults(self, vals):
        if vals.get('venue_maps_url'):
            return
        lat = vals.get('venue_latitude')
        lng = vals.get('venue_longitude')
        url = self._default_maps_url(lat, lng)
        if url:
            vals['venue_maps_url'] = url

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            self._apply_venue_defaults(vals)
        return super().create(vals_list)

    def write(self, vals):
        if ('venue_latitude' in vals or 'venue_longitude' in vals) and not vals.get('venue_maps_url'):
            vals = dict(vals)
            if len(self) == 1:
                rec = self
                lat = vals.get('venue_latitude', rec.venue_latitude)
                lng = vals.get('venue_longitude', rec.venue_longitude)
                url = self._default_maps_url(lat, lng)
                if url:
                    vals['venue_maps_url'] = url
        return super().write(vals)

    def get_venue_editor_data(self):
        self.ensure_one()
        return {
            'client_id': self.id,
            'code': self.code,
            'name': self.name,
            'venue_latitude': self.venue_latitude,
            'venue_longitude': self.venue_longitude,
            'venue_address': self.venue_address or '',
            'venue_maps_url': self.venue_maps_url or '',
        }

    @api.model
    def normalize_code(self, code):
        return (code or '').strip().upper()

    @api.model
    def get_by_code(self, code):
        normalized = self.normalize_code(code)
        local = self.sudo().search([
            ('code', '=', LOCAL_CODE),
            ('active', '=', True),
        ], limit=1)
        if not local:
            return local
        if normalized == LOCAL_CODE:
            return local
        cfg = self.env['sedana.baileys.client']._config()
        if cfg.get('whatsapp_provider') == 'wa_hub' and normalized:
            return local
        hub_code = self.normalize_code(cfg.get('hub_tenant_code'))
        if hub_code and normalized == hub_code:
            return local
        return self.browse()

    @api.model
    def get_local(self):
        return self.get_by_code(LOCAL_CODE)

    @api.model
    def _migrate_rossignol_venue(self):
        client = self.sudo().search([('code', '=', LOCAL_CODE)], limit=1)
        if not client:
            return
        client.write({
            'venue_latitude': 6.1890569,
            'venue_longitude': 1.2395867,
            'venue_address': "Kégué, à 200m de l'Hôtel O'Balkan, Lomé, Togo",
            'venue_maps_url': (
                'https://www.google.com/maps/dir/?api=1&destination=6.1890569,1.2395867'
            ),
        })

    @api.model
    def sync_urls_from_config(self):
        """Synchronise booking/payment depuis ir.config_parameter."""
        client = self.get_local()
        if not client:
            return
        ICP = self.env['ir.config_parameter'].sudo()
        client.write({
            'booking_url': ICP.get_param(f'{PARAM_PREFIX}booking_url', ''),
            'payment_url': ICP.get_param(f'{PARAM_PREFIX}payment_url', ''),
        })

    def get_hub_outbound_api_key(self):
        self.ensure_one()
        primary = self.hub_api_key_ids.filtered(lambda k: k.active and k.is_primary)[:1]
        if not primary:
            primary = self.hub_api_key_ids.filtered('active')[:1]
        if primary:
            return primary.api_key
        return (self.hub_api_key or '').strip()

    def is_hub_api_key_valid(self, api_key):
        self.ensure_one()
        token = (api_key or '').strip()
        if not token:
            active = self.hub_api_key_ids.filtered('active')
            return not active and not (self.hub_api_key or '').strip()
        active_keys = self.hub_api_key_ids.filtered('active').mapped('api_key')
        if token in active_keys:
            return True
        legacy = (self.hub_api_key or '').strip()
        return bool(legacy) and token == legacy

    @api.model
    def sync_hub_api_keys(self, keys=None):
        """Synchronise les clés actives depuis le hub (liste de dicts ou clé unique legacy)."""
        client = self.get_local()
        if not client:
            return

        if isinstance(keys, str):
            keys = [{'api_key': keys, 'name': 'Clé hub', 'is_primary': True}]
        if not keys:
            single = (os.environ.get('ROSSIGNOL_BACKEND_API_KEY', '') or '').strip()
            if not single:
                single = self.env['ir.config_parameter'].sudo().get_param(
                    f'{PARAM_PREFIX}hub_api_key', '',
                )
            if single:
                keys = [{'api_key': single, 'name': 'Clé hub', 'is_primary': True}]

        if not keys:
            return

        HubKey = self.env['sedana.whatsapp.client.hub_api_key'].sudo()
        seen_ids = set()
        primary_key = False
        now = fields.Datetime.now()

        for item in keys:
            token = (item.get('api_key') or '').strip()
            if not token:
                continue
            hub_key_id = item.get('id') or item.get('hub_key_id')
            domain = [('client_id', '=', client.id), ('api_key', '=', token)]
            existing = HubKey.search(domain, limit=1)
            vals = {
                'name': item.get('name') or 'Clé hub',
                'active': True,
                'is_primary': bool(item.get('is_primary')),
                'synced_at': now,
            }
            if hub_key_id:
                vals['hub_key_id'] = hub_key_id
            if existing:
                existing.write(vals)
                rec = existing
            else:
                rec = HubKey.create({
                    'client_id': client.id,
                    'api_key': token,
                    **vals,
                })
            seen_ids.add(rec.id)
            if rec.is_primary:
                primary_key = token

        if seen_ids:
            stale = HubKey.search([
                ('client_id', '=', client.id),
                ('id', 'not in', list(seen_ids)),
            ])
            stale.write({'active': False})

        if not primary_key:
            primary = HubKey.search([
                ('client_id', '=', client.id),
                ('active', '=', True),
                ('is_primary', '=', True),
            ], limit=1)
            if not primary:
                primary = HubKey.search([
                    ('client_id', '=', client.id),
                    ('active', '=', True),
                ], limit=1)
            primary_key = primary.api_key if primary else keys[0].get('api_key')

        if primary_key:
            client.write({'hub_api_key': primary_key})
            self.env['ir.config_parameter'].sudo().set_param(
                f'{PARAM_PREFIX}hub_api_key', primary_key,
            )

    @api.model
    def sync_hub_api_key(self):
        self.sync_hub_api_keys()

    @api.model
    def _migrate_legacy_hub_api_key(self):
        client = self.sudo().get_local()
        if not client or not client.hub_api_key:
            return
        HubKey = self.env['sedana.whatsapp.client.hub_api_key'].sudo()
        if HubKey.search_count([('client_id', '=', client.id)]):
            return
        HubKey.create({
            'client_id': client.id,
            'name': 'Clé initiale',
            'api_key': client.hub_api_key,
            'is_primary': True,
        })