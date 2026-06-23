# -*- coding: utf-8 -*-
import os
import re
import urllib.parse

from odoo import http
from odoo.http import request

from odoo.addons.rossignol_booking.controllers.main import (
    success_response,
    handle_exceptions,
)

PARAM_PREFIX = 'sedana_baileys.'
DEFAULT_WABA_PHONE = '+22870422148'


class WhatsAppEntryController(http.Controller):

    @http.route('/api/v1/whatsapp/entry', type='http', auth='none', methods=['GET'], csrf=False, cors='*')
    @handle_exceptions
    def whatsapp_entry(self):
        """Informations publiques pour démarrer une réservation via WhatsApp."""
        Baileys = request.env['sedana.baileys.client'].sudo()
        Cloud = request.env['sedana.whatsapp.cloud.client'].sudo()
        config = Baileys._config()
        cloud_cfg = Cloud._config()
        ICP = request.env['ir.config_parameter'].sudo()
        Tenant = request.env['sedana.whatsapp.tenant'].sudo()

        status = Baileys.probe_status() or {}
        rossignol = Tenant.get_by_code('ROSSIGNOL')

        cloud_active = bool(cloud_cfg.get('enabled') and cloud_cfg.get('api_key'))
        baileys_connected = bool(config.get('enabled') and status.get('connected'))

        enabled = cloud_active or config.get('enabled')
        connected = cloud_active or baileys_connected

        waba_phone = (
            os.environ.get('WHATSAPP_CLOUD_PHONE', '').strip()
            or ICP.get_param(f'{PARAM_PREFIX}whatsapp_phone', '')
            or DEFAULT_WABA_PHONE
        )
        if cloud_active:
            phone = waba_phone
        elif baileys_connected:
            phone = status.get('phone') or waba_phone
        else:
            phone = waba_phone

        digits = re.sub(r'\D', '', phone or '')
        if digits.startswith('00'):
            digits = digits[2:]

        prefill = 'ROSSIGNOL MENU'
        wa_url = ''
        if digits:
            wa_url = f'https://wa.me/{digits}?text={urllib.parse.quote(prefill)}'

        trigger_phrases = [
            {
                'text': 'ROSSIGNOL MENU',
                'label': 'Démarrer la session',
                'description': (
                    'Ouvre la session Rossignol Karaoké sur WhatsApp '
                    '(message pré-rempli par le QR code).'
                ),
            },
            {
                'text': '1',
                'label': 'Confirmer le démarrage',
                'description': (
                    'Répondez *1* lorsque l\'assistant demande si vous êtes prêt '
                    'à démarrer sur Rossignol Karaoké.'
                ),
            },
            {
                'text': 'RESERVER',
                'label': 'Raccourci réservation',
                'description': (
                    'Démarre directement la réservation si vous avez déjà une '
                    'session active, ou lance Rossignol automatiquement.'
                ),
            },
        ]

        flow_steps = [
            {
                'number': '1',
                'label': 'Réserver une salle',
                'description': (
                    'Parcours guidé : salle, date, heure, durée. '
                    'À la confirmation, vous recevez une référence RES/… avant le paiement.'
                ),
            },
            {
                'number': '2',
                'label': 'Voir les salles',
                'description': 'Liste des salles disponibles et tarifs.',
            },
            {
                'number': '3',
                'label': 'Menu / Aide',
                'description': 'Réaffiche le menu numéroté à tout moment.',
            },
            {
                'number': '4',
                'label': 'Payer une réservation',
                'description': (
                    'Tapez *PAYER* ou *PAYER RES/2026/00001* — le créneau est revérifié '
                    'avant l\'envoi du lien Mobile Money.'
                ),
            },
            {
                'number': '0',
                'label': 'Menu global SEDANA',
                'description': 'Tapez *GLOBAL MENU* pour changer d\'établissement.',
            },
        ]

        return success_response({
            'enabled': enabled,
            'connected': connected,
            'channel': 'cloud' if cloud_active else ('baileys' if baileys_connected else 'none'),
            'phone': phone,
            'wa_url': wa_url,
            'prefill_message': prefill,
            'tenant_code': rossignol.code if rossignol else 'ROSSIGNOL',
            'tenant_name': rossignol.name if rossignol else 'Rossignol Karaoké',
            'trigger_phrases': trigger_phrases,
            'flow_steps': flow_steps,
        })