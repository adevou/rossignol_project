# -*- coding: utf-8 -*-
from odoo import models


class ReservationInherit(models.Model):
    _inherit = 'rossignol.reservation'

    def create(self, vals):
        reservations = super().create(vals)
        Notify = self.env['sedana.baileys.notification']
        for reservation in reservations:
            if reservation.state != 'cancelled':
                Notify.notify_reservation_created(reservation)
        return reservations

    def write(self, vals):
        previous_states = {r.id: r.state for r in self} if 'state' in vals else {}
        result = super().write(vals)
        Notify = self.env['sedana.baileys.notification']
        for reservation in self:
            if 'state' not in vals:
                continue
            prev = previous_states.get(reservation.id)
            if vals.get('state') == 'confirmed' and prev != 'confirmed':
                Notify.notify_reservation_confirmed(reservation)
            elif vals.get('state') == 'cancelled' and prev != 'cancelled':
                Notify.notify_reservation_cancelled(reservation)
        return result