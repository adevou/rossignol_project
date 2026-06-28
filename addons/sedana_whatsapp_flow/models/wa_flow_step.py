# -*- coding: utf-8 -*-
from odoo import fields, models


class SedanaWaFlowStep(models.Model):
    _name = 'sedana.wa.flow.step'
    _description = 'Étape de parcours WhatsApp'
    _order = 'flow_id, sequence, id'

    flow_id = fields.Many2one(
        'sedana.wa.flow', required=True, ondelete='cascade', index=True,
    )
    sequence = fields.Integer(default=10)
    key = fields.Char(required=True, index=True, help='Identifiant technique stable.')
    name = fields.Char(required=True, translate=True)
    step_type = fields.Selection([
        ('start', 'Départ'),
        ('menu', 'Menu numéroté'),
        ('message', 'Message'),
        ('input', 'Saisie utilisateur'),
        ('condition', 'Condition'),
        ('action', 'Action métier'),
        ('end', 'Fin'),
    ], required=True, default='message')
    session_state = fields.Char(
        string='État session',
        help='Valeur écrite dans sedana.whatsapp.session.state.',
    )
    action_code = fields.Selection(
        selection='_selection_action_codes',
        string='Action',
        default='none',
    )
    input_mode = fields.Selection([
        ('text', 'Texte libre'),
        ('digit', 'Choix numéroté'),
        ('otp', 'Code OTP'),
        ('dynamic_list', 'Liste dynamique'),
    ], default='text')
    wait_for_input = fields.Boolean(
        default=True,
        help='Attend une réponse utilisateur avant de suivre une transition.',
    )
    pos_x = fields.Float(string='Position X', default=80)
    pos_y = fields.Float(string='Position Y', default=80)
    notes = fields.Text(string='Notes développeur')
    outbound_ids = fields.One2many(
        'sedana.wa.flow.outbound', 'step_id', string='Messages envoyés',
    )
    transition_out_ids = fields.One2many(
        'sedana.wa.flow.transition', 'from_step_id', string='Transitions sortantes',
    )
    transition_in_ids = fields.One2many(
        'sedana.wa.flow.transition', 'to_step_id', string='Transitions entrantes',
    )

    @classmethod
    def _selection_action_codes(cls):
        from .wa_flow import ACTION_CODES
        return ACTION_CODES