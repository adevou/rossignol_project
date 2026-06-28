# -*- coding: utf-8 -*-
import json

from odoo import http
from odoo.http import request

from odoo.addons.sedana_baileys.controllers.whatsapp_entry import WhatsAppEntryController


class WhatsAppEntryFlowController(WhatsAppEntryController):

    @http.route('/api/v1/whatsapp/entry', type='http', auth='none', methods=['GET'], csrf=False, cors='*')
    def whatsapp_entry(self):
        response = super().whatsapp_entry()
        try:
            body = json.loads(response.get_data(as_text=True))
            data = body.get('data') or {}
            tenant_code = data.get('tenant_code') or 'ROSSIGNOL'
            db_steps = request.env['sedana.wa.flow'].sudo().get_public_flow_steps(tenant_code)
            if db_steps:
                data['flow_steps'] = db_steps
                data['flow_source'] = 'sedana.wa.flow'
                body['data'] = data
                response.set_data(json.dumps(body, ensure_ascii=False).encode('utf-8'))
        except Exception:
            pass
        return response