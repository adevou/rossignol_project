# -*- coding: utf-8 -*-
from odoo import fields, models


class SedanaWaFlowTransition(models.Model):
    _name = 'sedana.wa.flow.transition'
    _description = 'Transition entre étapes WhatsApp'
    _order = 'flow_id, sequence, id'

    flow_id = fields.Many2one(
        'sedana.wa.flow', required=True, ondelete='cascade', index=True,
    )
    sequence = fields.Integer(default=10)
    from_step_id = fields.Many2one(
        'sedana.wa.flow.step', required=True, ondelete='cascade',
    )
    to_step_id = fields.Many2one(
        'sedana.wa.flow.step', required=True, ondelete='cascade',
    )
    label = fields.Char(string='Libellé', help='Texte affiché sur le lien dans l\'éditeur.')
    trigger_type = fields.Selection([
        ('any', 'Toute entrée'),
        ('digit', 'Chiffre / numéro'),
        ('keyword', 'Mot-clé'),
        ('regex', 'Expression régulière'),
        ('action_ok', 'Action réussie'),
        ('action_fail', 'Action échouée'),
        ('default', 'Par défaut'),
    ], required=True, default='any')
    trigger_value = fields.Char(
        string='Valeur déclencheur',
        help='Ex. 1, menu, ^code , payer',
    )
    condition_expr = fields.Char(
        string='Condition',
        help='Expression simple : state==recap, has_reservation, lang==fr',
    )
    branch = fields.Selection([
        ('default', 'Défaut'),
        ('true', 'Vrai'),
        ('false', 'Faux'),
    ], default='default', string='Branche condition')