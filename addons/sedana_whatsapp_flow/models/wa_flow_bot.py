# -*- coding: utf-8 -*-
from odoo import api, models


class WhatsAppBotFlow(models.AbstractModel):
    _inherit = 'sedana.whatsapp.bot'

    @api.model
    def handle_client_incoming(self, phone, text, client=None, tenant=None, session=None,
                                 jid=None, channel=None, hub_consent_accepted=None, lang=None):
        Gate = self.env['sedana.whatsapp.consent.gate'].sudo()
        gate_result = Gate.handle_inbound(
            phone, text, session=session, channel=channel,
            hub_consent_accepted=hub_consent_accepted, lang=lang,
        )
        consent_msgs = Gate.unwrap_result(gate_result)
        if consent_msgs is not None:
            return consent_msgs

        client = client or tenant
        Session = self.env['sedana.whatsapp.session'].sudo()
        if not session:
            normalized = self.env['sedana.otp.verification'].normalize_phone(phone) if phone else False
            session = Session.get_or_create(normalized, jid=jid, channel=channel)

        body = (text or '').strip()
        if not body:
            return []

        Engine = self.env['sedana.wa.flow.engine'].sudo()
        flow = Engine.get_active_flow(client.code if client else 'ROSSIGNOL')
        if flow and flow.use_flow_engine:
            if client and client.code:
                session.set_client(client.code)
            routed = Engine.handle(session, body, client)
            if routed is not None:
                return routed

        return super().handle_client_incoming(
            phone, text, client=client, tenant=tenant, session=session,
            jid=jid, channel=channel,
            hub_consent_accepted=hub_consent_accepted, lang=lang,
        )

    @api.model
    def _start_booking_from_flow(self, session):
        result = session.start_booking()
        if result == 'otp_sent':
            return []
        return self._step_choose_salle(session)

    @api.model
    def _start_follow_reservation(self, session, client):
        return self._handle_follow_reservation(session, client, '')