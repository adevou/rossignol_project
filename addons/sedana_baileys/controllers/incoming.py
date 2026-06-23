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
        """Endpoint client — appelé par le hub SEDANA (mode fédéré)."""
        api_key = request.httprequest.headers.get('X-API-Key', '')
        tenant_code = request.httprequest.headers.get('X-Tenant-Code', '')

        try:
            data = json.loads(request.httprequest.data.decode('utf-8') or '{}')
        except (json.JSONDecodeError, UnicodeDecodeError):
            return error_response('JSON invalide', 400, request_obj=request)

        tenant_code = tenant_code or data.get('tenant_code', '')
        Tenant = request.env['sedana.whatsapp.tenant'].sudo()
        tenant = Tenant.get_by_code(tenant_code)
        if not tenant:
            return error_response('Tenant inconnu', 404, code='TENANT_NOT_FOUND', request_obj=request)

        expected_key = tenant.backend_api_key or ''
        if expected_key and api_key != expected_key:
            return error_response('Non autorisé', 401, code='UNAUTHORIZED', request_obj=request)

        phone = data.get('phone')
        text = data.get('text', '')
        jid = data.get('jid')
        channel = data.get('channel') or 'cloud'

        if not phone and not jid:
            return error_response('phone ou jid requis', 400, request_obj=request)

        Session = request.env['sedana.whatsapp.session'].sudo()
        normalized = Session.normalize_phone(phone) if phone else False
        session = Session.get_or_create(normalized, jid=jid, channel=channel)
        session.set_tenant(tenant.code)

        Bot = request.env['sedana.whatsapp.bot'].sudo()
        messages = Bot.handle_client_incoming(
            phone, text, tenant=tenant, session=session, jid=jid, channel=channel,
        )

        return success_response({
            'handled': True,
            'messages': messages or [],
            'session_state': session.state,
            'tenant_code': tenant.code,
        }, request_obj=request)