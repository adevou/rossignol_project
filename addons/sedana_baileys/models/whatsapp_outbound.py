# -*- coding: utf-8 -*-
import logging

from odoo import api, models

_logger = logging.getLogger(__name__)


class WhatsAppOutbound(models.AbstractModel):
    _name = 'sedana.whatsapp.outbound'
    _description = 'Envoi WhatsApp unifié (Cloud API / Baileys)'

    @api.model
    def send_text(self, phone, text, jid=None, channel=None):
        if not phone or not text:
            return False

        Cloud = self.env['sedana.whatsapp.cloud.client']
        Baileys = self.env['sedana.baileys.client']
        cloud_cfg = Cloud._config()

        use_cloud = channel == 'cloud' or (
            channel != 'baileys' and cloud_cfg.get('enabled') and cloud_cfg.get('api_key')
        )

        if use_cloud:
            if Cloud.send_text(phone, text):
                _logger.info('WhatsApp Cloud — message envoyé vers %s', phone)
                return True
            if channel == 'cloud':
                _logger.error('WhatsApp Cloud — échec envoi vers %s', phone)
                return False

        if channel == 'cloud':
            return False

        ok = Baileys.send_text(phone, text, jid=jid)
        if ok:
            _logger.info('WhatsApp Baileys — message envoyé vers %s', phone)
        return ok

    @api.model
    def send_messages(self, phone, messages, jid=None, channel=None):
        if not messages:
            return False

        sent_any = False
        for msg in messages:
            if msg.get('type', 'text') != 'text':
                _logger.warning('WhatsApp — type non supporté : %s', msg.get('type'))
                continue
            ok = self.send_text(phone, msg.get('text', ''), jid=jid, channel=channel)
            sent_any = sent_any or ok
        return sent_any