# -*- coding: utf-8 -*-
from odoo import fields, models


class WhatsAppSessionFlow(models.Model):
    _inherit = 'sedana.whatsapp.session'

    flow_step_id = fields.Many2one(
        'sedana.wa.flow.step',
        string='Étape flow courante',
        ondelete='set null',
        index=True,
    )

    def cancel(self, keep_pending_reservation=False):
        res = super().cancel(keep_pending_reservation=keep_pending_reservation)
        self.write({'flow_step_id': False})
        return res