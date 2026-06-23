# -*- coding: utf-8 -*-
import json
import logging
import os

from odoo import http
from odoo.http import request

from odoo.addons.rossignol_booking.controllers.main import (
    success_response,
    error_response,
    handle_exceptions,
)

_logger = logging.getLogger(__name__)


def _wa_admin_key():
    return (
        os.environ.get('WA_HUB_ADMIN_API_KEY', '')
        or request.env['ir.config_parameter'].sudo().get_param(
            'sedana_whatsapp.hub_admin_api_key', '',
        )
    )


def _check_wa_admin():
    api_key = request.httprequest.headers.get('X-API-Key', '')
    expected = _wa_admin_key()
    if not expected or api_key != expected:
        return error_response('Non autorisé', 401, request_obj=request)
    return None


class WhatsAppHubAdminController(http.Controller):

    @http.route(
        '/api/v1/whatsapp/health',
        type='http',
        auth='none',
        methods=['GET'],
        csrf=False,
        cors='*',
    )
    @handle_exceptions
    def hub_health(self):
        Cloud = request.env['sedana.whatsapp.cloud.client'].sudo()
        cfg = Cloud._config()
        tenants = request.env['sedana.whatsapp.tenant'].sudo().search_count([('active', '=', True)])
        sessions = request.env['sedana.whatsapp.session'].sudo().search_count([
            ('active', '=', True),
            ('state', 'not in', ['idle', 'completed']),
        ])
        return success_response({
            'service': 'sedana-wa-hub',
            'cloud_enabled': cfg.get('enabled'),
            'cloud_api_base': cfg.get('api_base'),
            'active_tenants': tenants,
            'active_sessions': sessions,
        }, request_obj=request)

    @http.route(
        '/api/v1/whatsapp/tenants',
        type='http',
        auth='none',
        methods=['GET', 'POST'],
        csrf=False,
        cors='*',
    )
    @handle_exceptions
    def tenants(self):
        denied = _check_wa_admin()
        if denied:
            return denied

        Tenant = request.env['sedana.whatsapp.tenant'].sudo()

        if request.httprequest.method == 'GET':
            rows = Tenant.search([], order='sequence, code')
            return success_response({
                'tenants': [{
                    'id': t.id,
                    'code': t.code,
                    'name': t.name,
                    'active': t.active,
                    'sequence': t.sequence,
                    'backend_url': t.backend_url,
                    'booking_url': t.booking_url,
                    'payment_url': t.payment_url,
                    'backend_last_status': t.backend_last_status,
                } for t in rows],
            }, request_obj=request)

        try:
            data = json.loads(request.httprequest.data.decode('utf-8') or '{}')
        except (json.JSONDecodeError, UnicodeDecodeError):
            return error_response('JSON invalide', 400, request_obj=request)

        code = Tenant.normalize_code(data.get('code'))
        if not code or not data.get('name'):
            return error_response('code et name requis', 400, request_obj=request)

        tenant = Tenant.create({
            'code': code,
            'name': data['name'],
            'active': data.get('active', True),
            'sequence': data.get('sequence', 10),
            'backend_url': data.get('backend_url'),
            'backend_api_key': data.get('backend_api_key'),
            'booking_url': data.get('booking_url'),
            'payment_url': data.get('payment_url'),
        })
        return success_response({'tenant_id': tenant.id, 'code': tenant.code}, request_obj=request)

    @http.route(
        '/api/v1/whatsapp/sessions',
        type='http',
        auth='none',
        methods=['GET'],
        csrf=False,
        cors='*',
    )
    @handle_exceptions
    def sessions(self):
        denied = _check_wa_admin()
        if denied:
            return denied

        Session = request.env['sedana.whatsapp.session'].sudo()
        domain = [('active', '=', True)]
        tenant_code = request.httprequest.args.get('tenant_code')
        if tenant_code:
            domain.append(('tenant_code', '=', tenant_code.upper()))

        rows = Session.search(domain, limit=100, order='last_activity desc')
        return success_response({
            'sessions': [{
                'id': s.id,
                'phone_masked': self._mask_phone(s.phone),
                'tenant_code': s.tenant_code,
                'state': s.state,
                'channel': s.message_channel,
                'last_activity': s.last_activity,
            } for s in rows],
        }, request_obj=request)

    @staticmethod
    def _mask_phone(phone):
        if not phone or len(phone) < 6:
            return phone
        return f'{phone[:4]}***{phone[-3:]}'

    @http.route(
        '/api/v1/whatsapp/webhook/register',
        type='http',
        auth='none',
        methods=['POST'],
        csrf=False,
        cors='*',
    )
    @handle_exceptions
    def register_webhook(self):
        denied = _check_wa_admin()
        if denied:
            return denied

        ICP = request.env['ir.config_parameter'].sudo()
        base = (
            os.environ.get('PUBLIC_WA_API_URL', '')
            or ICP.get_param('sedana_whatsapp.wa_api_url', '')
            or os.environ.get('PUBLIC_API_URL', '')
            or ICP.get_param('sedana_baileys.odoo_public_url', '')
        )
        if not base:
            return error_response('PUBLIC_WA_API_URL non configuré', 400, request_obj=request)

        webhook_url = f"{base.rstrip('/')}/api/v1/whatsapp/cloud/webhook"
        Cloud = request.env['sedana.whatsapp.cloud.client'].sudo()
        ok = Cloud.register_webhook(webhook_url)
        if not ok:
            return error_response('Échec enregistrement webhook 360dialog', 502, request_obj=request)

        return success_response({'webhook_url': webhook_url}, request_obj=request)