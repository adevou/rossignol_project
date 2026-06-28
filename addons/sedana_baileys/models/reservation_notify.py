# -*- coding: utf-8 -*-
import logging

from odoo import api, models

_logger = logging.getLogger(__name__)


class BaileysReservationNotify(models.AbstractModel):
    _name = 'sedana.baileys.notification'
    _description = 'Notifications WhatsApp transactionnelles'

    @api.model
    def _send_if_enabled(self, phone, text):
        if not phone or not text:
            return
        config = self.env['sedana.baileys.client']._config()
        if not config.get('enabled'):
            return
        self.env['sedana.whatsapp.outbound'].send_text(phone, text)

    @api.model
    def notify_reservation_created(self, reservation):
        phone = reservation.client_telephone or (reservation.client_id.telephone if reservation.client_id else None)
        if not phone:
            return
        text = (
            f"ROSSIGNOL - Réservation {reservation.reference} enregistrée.\n"
            f"Salle : {reservation.salle_id.name}\n"
            f"Date : {reservation.date_debut}\n"
            f"Montant : {int(reservation.montant_total):,} FCFA\n"
            "En attente de confirmation.".replace(',', ' ')
        )
        self._send_if_enabled(phone, text)

    @api.model
    def notify_reservation_confirmed(self, reservation):
        phone = reservation.client_telephone or (reservation.client_id.telephone if reservation.client_id else None)
        if not phone:
            return
        text = (
            f"ROSSIGNOL - Réservation {reservation.reference} CONFIRMÉE !\n"
            f"{reservation.salle_id.name} - {reservation.date_debut}\n"
            f"À payer sur place : {int(reservation.montant_total):,} FCFA".replace(',', ' ')
        )
        self._send_if_enabled(phone, text)

    @api.model
    def notify_reservation_cancelled(self, reservation):
        phone = reservation.client_telephone or (reservation.client_id.telephone if reservation.client_id else None)
        if not phone:
            return
        text = f"ROSSIGNOL - Réservation {reservation.reference} ANNULÉE."
        self._send_if_enabled(phone, text)