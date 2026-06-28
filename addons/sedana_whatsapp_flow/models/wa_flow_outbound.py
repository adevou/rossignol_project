# -*- coding: utf-8 -*-
import json

from odoo import api, fields, models
from odoo.exceptions import ValidationError


class SedanaWaFlowOutbound(models.Model):
    _name = 'sedana.wa.flow.outbound'
    _description = 'Message sortant WhatsApp (flow)'
    _order = 'step_id, sequence, id'

    step_id = fields.Many2one(
        'sedana.wa.flow.step', required=True, ondelete='cascade', index=True,
    )
    sequence = fields.Integer(default=10)
    lang = fields.Selection([
        ('', 'Toutes langues'),
        ('fr', 'Français'),
        ('en', 'English'),
    ], default='')
    msg_type = fields.Selection([
        ('text', 'Texte'),
        ('interactive_buttons', 'Boutons interactifs'),
        ('interactive_cta_url', 'Bouton lien (CTA)'),
        ('interactive_media_carousel', 'Carrousel média (360dialog)'),
        ('interactive_location_request', 'Demande de position (360dialog)'),
        ('image', 'Image'),
        ('location', 'Localisation (360dialog)'),
    ], required=True, default='text')
    location_latitude = fields.Float(string='Latitude', digits=(10, 7))
    location_longitude = fields.Float(string='Longitude', digits=(10, 7))
    location_name = fields.Char(string='Nom lieu')
    location_address = fields.Char(string='Adresse lieu')
    body = fields.Text(string='Corps du message', translate=True)
    buttons_json = fields.Text(
        string='Boutons (JSON)',
        default='[]',
        help='[{"id":"1","title":"Oui"},{"id":"2","title":"Non"}]',
    )
    cta_url = fields.Char(string='URL CTA')
    cta_label = fields.Char(string='Libellé bouton CTA')
    image_url = fields.Char(string='URL image')
    caption = fields.Char(string='Légende image')
    carousel_json = fields.Text(
        string='Cartes carrousel (JSON)',
        default='[]',
        help=(
            '[{"card_index":0,"header_type":"image","media_url":"https://…",'
            '"body":"Texte carte","button_type":"cta_url",'
            '"cta_display_text":"Réserver","cta_url":"https://…"}]'
        ),
    )

    @api.constrains('buttons_json', 'carousel_json')
    def _check_json_payloads(self):
        for rec in self:
            raw = (rec.buttons_json or '[]').strip()
            if raw:
                try:
                    data = json.loads(raw)
                except json.JSONDecodeError as exc:
                    raise ValidationError(f'Boutons JSON invalides : {exc}') from exc
                if not isinstance(data, list):
                    raise ValidationError('buttons_json doit être un tableau JSON.')
            raw_carousel = (rec.carousel_json or '[]').strip()
            if raw_carousel:
                try:
                    cards = json.loads(raw_carousel)
                except json.JSONDecodeError as exc:
                    raise ValidationError(f'Carrousel JSON invalide : {exc}') from exc
                if not isinstance(cards, list):
                    raise ValidationError('carousel_json doit être un tableau JSON.')

    @api.model
    def _migrate_unify_choice_format(self):
        menu_body = (
            '*Menu Rossignol Karaoké*\n'
            '*1* -- Réserver une salle\n'
            '*2* -- Voir les salles\n'
            '*3* -- Suivre ma réservation\n'
            '*4* -- Venir à Rossignol (localisation)\n'
            '*5* -- Payer\n'
            '*0* -- Menu SEDANA PLUS'
        )
        outbound = self.sudo().search([
            ('step_id.key', '=', 'tenant_menu'),
            ('lang', '=', 'fr'),
        ])
        if outbound:
            outbound.write({'body': menu_body})

    def to_bot_payload(self):
        """Convertit en dict compatible sedana.whatsapp.outbound."""
        self.ensure_one()
        if self.msg_type == 'text':
            return {'type': 'text', 'text': self.body or ''}
        if self.msg_type == 'interactive_buttons':
            try:
                buttons = json.loads(self.buttons_json or '[]')
            except json.JSONDecodeError:
                buttons = []
            return {
                'type': 'interactive_buttons',
                'body': self.body or '',
                'buttons': buttons,
            }
        if self.msg_type == 'interactive_cta_url':
            return {
                'type': 'interactive_cta_url',
                'body': self.body or '',
                'display_text': self.cta_label or 'Ouvrir',
                'url': self.cta_url or '',
            }
        if self.msg_type == 'image':
            return {
                'type': 'image',
                'image_url': self.image_url or '',
                'caption': self.caption or self.body or '',
            }
        if self.msg_type == 'location':
            return {
                'type': 'location',
                'latitude': self.location_latitude,
                'longitude': self.location_longitude,
                'name': self.location_name or '',
                'address': self.location_address or self.body or '',
            }
        if self.msg_type == 'interactive_location_request':
            return {
                'type': 'interactive_location_request',
                'body': self.body or '',
            }
        if self.msg_type == 'interactive_media_carousel':
            try:
                cards = json.loads(self.carousel_json or '[]')
            except json.JSONDecodeError:
                cards = []
            return {
                'type': 'interactive_media_carousel',
                'body': self.body or '',
                'cards': cards,
            }
        return {'type': 'text', 'text': self.body or ''}