# -*- coding: utf-8 -*-
from odoo import api, fields, models


class WhatsAppMessageLog(models.Model):
    _name = 'sedana.whatsapp.message.log'
    _description = 'Journal messages WhatsApp hub'
    _order = 'create_date desc'

    phone = fields.Char(string='Téléphone', index=True)
    tenant_code = fields.Char(string='Code client', index=True)
    direction = fields.Selection(
        [('inbound', 'Entrant'), ('outbound', 'Sortant')],
        string='Direction',
        required=True,
        index=True,
    )
    message_type = fields.Char(string='Type', default='text')
    body = fields.Text(string='Contenu')
    wamid = fields.Char(string='ID Meta', index=True)
    channel = fields.Selection(
        [('cloud', 'Cloud API'), ('baileys', 'Baileys')],
        string='Canal',
    )
    error = fields.Text(string='Erreur')
    session_id = fields.Many2one('sedana.whatsapp.session', string='Session')

    @api.model
    def log_message(self, *, phone, direction, body='', tenant_code=None,
                    message_type='text', wamid=None, channel=None, error=None,
                    session=None):
        return self.sudo().create({
            'phone': phone,
            'tenant_code': tenant_code,
            'direction': direction,
            'message_type': message_type,
            'body': body,
            'wamid': wamid,
            'channel': channel,
            'error': error,
            'session_id': session.id if session else False,
        })