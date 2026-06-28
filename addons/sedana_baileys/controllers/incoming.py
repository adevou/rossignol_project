# -*- coding: utf-8 -*-
import json
import logging

from odoo import http
from odoo.http import request

from odoo.addons.rossignol_booking.controllers.main import (
    success_response,
    error_response,
    handle_exceptions,
)

_logger = logging.getLogger(__name__)


class WhatsAppIncomingController(http.Controller):

    @http.route(
        '/api/v1/whatsapp/incoming',
        type='http',
        auth='none',
        methods=['POST'],
        csrf=False,
        cors='*',
    )
    @handle_exceptions
    def incoming_message(self):
        """Endpoint client - appelé par le hub SEDANA (mode fédéré)."""
        api_key = request.httprequest.headers.get('X-API-Key', '')
        tenant_code = request.httprequest.headers.get('X-Tenant-Code', '')

        try:
            data = json.loads(request.httprequest.data.decode('utf-8') or '{}')
        except (json.JSONDecodeError, UnicodeDecodeError):
            return error_response('JSON invalide', 400, request_obj=request)

        tenant_code = tenant_code or data.get('tenant_code', '')
        Client = request.env['sedana.whatsapp.client'].sudo()
        client = Client.get_by_code(tenant_code)
        if not client:
            return error_response('Client inconnu', 404, code='CLIENT_NOT_FOUND', request_obj=request)

        if not client.is_hub_api_key_valid(api_key):
            return error_response('Non autorisé', 401, code='UNAUTHORIZED', request_obj=request)

        phone = data.get('phone')
        text = (data.get('text') or '').strip()
        location = data.get('location') or {}
        jid = data.get('jid')
        channel = data.get('channel') or 'cloud'
        lang = (
            data.get('lang')
            or request.httprequest.headers.get('X-Hub-Lang', '')
        )

        if not phone and not jid:
            return error_response('phone ou jid requis', 400, request_obj=request)

        lat = location.get('latitude')
        lng = location.get('longitude')
        has_location = lat is not None and lng is not None

        if not text and not has_location:
            return success_response({
                'handled': False,
                'messages': [],
                'reason': 'empty_message',
            }, request_obj=request)

        Session = request.env['sedana.whatsapp.session'].sudo()
        normalized = Session.normalize_phone(phone) if phone else False
        session = Session.get_or_create(normalized, jid=jid, channel=channel)
        session.set_client(client.code)
        if lang:
            session.set_lang(lang)

        hub_consent_accepted = data.get('consent_accepted')

        Bot = request.env['sedana.whatsapp.bot'].sudo()
        Gate = request.env['sedana.whatsapp.consent.gate'].sudo()
        if has_location:
            messages = Bot.handle_client_location(
                phone, lat, lng,
                client=client, session=session, jid=jid, channel=channel,
                name=location.get('name') or '',
                address=location.get('address') or '',
                hub_consent_accepted=hub_consent_accepted,
                lang=lang,
            )
        else:
            messages = Bot.handle_client_incoming(
                phone, text, client=client, session=session, jid=jid, channel=channel,
                hub_consent_accepted=hub_consent_accepted,
                lang=lang,
            )

        consent_blocked = (
            hub_consent_accepted is not True
            and Gate.policy_enforced()
            and messages
            and any(m.get('type') == 'interactive_cta_url' for m in messages)
        )

        return success_response({
            'handled': True,
            'messages': messages or [],
            'session_state': session.state,
            'tenant_code': session.tenant_code or client.code,
            'release_hub_tenant': not session.tenant_code,
            'consent_blocked': consent_blocked,
        }, request_obj=request)