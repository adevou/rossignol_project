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
        Client = request.env['sedana.whatsapp.client'].sudo()

        status = Baileys.probe_status() or {}
        rossignol = Client.get_local()
        provider = config.get('whatsapp_provider') or 'baileys'

        hub_active = provider == 'wa_hub' and bool(
            config.get('hub_api_url') and rossignol and rossignol.get_hub_outbound_api_key(),
        )
        cloud_active = provider == 'cloud_360' and bool(
            cloud_cfg.get('enabled') and cloud_cfg.get('api_key'),
        )
        baileys_connected = provider == 'baileys' and bool(
            config.get('enabled') and status.get('connected'),
        )

        enabled = hub_active or cloud_active or config.get('enabled')
        connected = hub_active or cloud_active or baileys_connected

        waba_phone = (
            ICP.get_param(f'{PARAM_PREFIX}whatsapp_phone', '')
            or DEFAULT_WABA_PHONE
        )
        if hub_active or cloud_active:
            phone = waba_phone
        elif baileys_connected:
            phone = status.get('phone') or waba_phone
        else:
            phone = waba_phone

        digits = re.sub(r'\D', '', phone or '')
        if digits.startswith('00'):
            digits = digits[2:]

        prefill = 'PLUS'
        wa_url = ''
        if digits:
            wa_url = f'https://wa.me/{digits}?text={urllib.parse.quote(prefill)}'

        trigger_phrases = [
            {
                'text': 'PLUS',
                'label': 'SEDANA PLUS',
                'description': (
                    'Affiche le portail SEDANA PLUS : établissements disponibles '
                    'et commandes d\'accès.'
                ),
            },
            {
                'text': 'ROSKA',
                'label': 'Accéder à Rossignol',
                'description': (
                    'Ouvre directement le menu Rossignol Karaoké '
                    '(code établissement).'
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
                'description': (
                    'Catalogue avec photo de chaque salle, capacité, tarif et équipements.'
                ),
            },
            {
                'number': '3',
                'label': 'Suivre ma réservation',
                'description': (
                    'Consultez le statut de vos réservations. '
                    'Si le paiement est en attente, un lien Mobile Money est généré.'
                ),
            },
            {
                'number': '4',
                'label': 'Venir à Rossignol',
                'description': (
                    'Envoie la localisation GPS et un lien Google Maps '
                    '(message type location 360dialog).'
                ),
            },
            {
                'number': '5',
                'label': 'Payer une réservation',
                'description': (
                    'Tapez *PAYER* ou *PAYER RES/2026/00001* - le créneau est revérifié '
                    'avant l\'envoi du lien Mobile Money.'
                ),
            },
            {
                'number': '0',
                'label': 'Menu global SEDANA',
                'description': 'Tapez *PLUS* pour changer d\'établissement.',
            },
        ]

        return success_response({
            'enabled': enabled,
            'connected': connected,
            'channel': (
                'hub' if hub_active
                else 'cloud' if cloud_active
                else 'baileys' if baileys_connected
                else 'none'
            ),
            'phone': phone,
            'wa_url': wa_url,
            'prefill_message': prefill,
            'tenant_code': rossignol.code if rossignol else 'ROSSIGNOL',
            'tenant_name': rossignol.name if rossignol else 'Rossignol Karaoké',
            'trigger_phrases': trigger_phrases,
            'flow_steps': flow_steps,
        })