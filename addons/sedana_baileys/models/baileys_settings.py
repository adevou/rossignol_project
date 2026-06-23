# -*- coding: utf-8 -*-
from odoo import api, fields, models

PARAM_PREFIX = 'sedana_baileys.'


class SedanaBaileysSettings(models.TransientModel):
    _name = 'sedana.baileys.settings'
    _description = 'Configuration WhatsApp Pro'

    enabled = fields.Boolean(string='Activer WhatsApp')
    service_url = fields.Char(
        string='URL du service WhatsApp Pro',
        required=True,
        default='http://baileys:3002',
    )
    api_key = fields.Char(string='Clé API WhatsApp Pro', help='Identique à BAILEYS_API_KEY du microservice')
    otp_required = fields.Boolean(
        string='OTP obligatoire avant réservation',
        help='Si désactivé, le frontend contourne la vérification téléphone.',
    )
    booking_url = fields.Char(
        string='URL réservation (frontend)',
        default='http://localhost:3000/reservation',
    )
    payment_url = fields.Char(
        string='URL paiement (frontend)',
        default='http://localhost:3000/paiement',
    )
    odoo_public_url = fields.Char(
        string='URL publique Odoo',
        help='Utilisée pour les images salles envoyées sur WhatsApp.',
        default='http://web:8069',
    )
    booking_token_secret = fields.Char(
        string='Secret jeton booking',
        help='Signe les jetons OTP / session. Laissez vide pour conserver la valeur actuelle.',
    )

    link_phone = fields.Char(
        string='Numéro à lier',
        help='Format international, ex. +22890123456',
    )
    pairing_code = fields.Char(string='Code brut', readonly=True)

    status_connected = fields.Boolean(string='Connecté', readonly=True)
    status_phone = fields.Char(string='Numéro WhatsApp connecté', readonly=True)
    status_qr_pending = fields.Boolean(string='QR en attente', readonly=True)
    status_message = fields.Char(string='État', readonly=True)
    qr_data_url = fields.Char(string='QR data URL', readonly=True)
    qr_image = fields.Html(string='QR code', readonly=True, sanitize=False)
    pairing_code_display = fields.Html(string='Code de liaison', readonly=True, sanitize=False)

    @api.model
    def _load_config_defaults(self):
        ICP = self.env['ir.config_parameter'].sudo()
        cfg = self.env['sedana.baileys.client']._config()
        return {
            'enabled': cfg['enabled'],
            'service_url': cfg['service_url'],
            'api_key': cfg['api_key'],
            'otp_required': cfg['otp_required'],
            'booking_url': cfg['booking_url'],
            'payment_url': cfg['payment_url'],
            'odoo_public_url': cfg['odoo_public_url'],
            'booking_token_secret': ICP.get_param(f'{PARAM_PREFIX}booking_token_secret', ''),
        }

    @api.model
    def _qr_html(self, data_url):
        if not data_url:
            return (
                '<p class="text-muted mb-0">'
                'QR en cours de génération… Actualisez dans quelques secondes '
                'ou vérifiez que le service WhatsApp Pro est démarré.'
                '</p>'
            )
        return (
            '<div style="text-align:center">'
            '<p class="text-muted mb-2">'
            'WhatsApp → Appareils liés → Scanner un QR code'
            '</p>'
            f'<img src="{data_url}" alt="QR WhatsApp" '
            'style="max-width:280px;border:1px solid #ddd;border-radius:8px;'
            'padding:8px;background:#fff"/>'
            '</div>'
        )

    @api.model
    def _format_pairing_code(self, code):
        if not code:
            return ''
        cleaned = str(code).replace('-', '').strip().upper()
        if len(cleaned) >= 8:
            return f'{cleaned[:4]}-{cleaned[4:8]}'
        return cleaned

    @api.model
    def _pairing_code_html(self, code, phone=''):
        if not code:
            return (
                '<p class="text-muted mb-0">'
                'Saisissez le numéro WhatsApp à lier, puis cliquez sur '
                '« Obtenir le code de liaison ».'
                '</p>'
            )
        formatted = self._format_pairing_code(code)
        phone_hint = f'<p class="text-muted mb-2">Numéro : {phone}</p>' if phone else ''
        return (
            '<div style="text-align:center;padding:12px 0">'
            '<p class="text-muted mb-2">'
            'WhatsApp → Appareils liés → Lier avec un numéro de téléphone'
            '</p>'
            f'{phone_hint}'
            f'<div style="font-size:2rem;font-weight:700;letter-spacing:0.3em;'
            f'font-family:monospace;color:#1a1a4e">{formatted}</div>'
            '<p class="text-muted mt-2 mb-0">Le code expire rapidement — saisissez-le dans l’app.</p>'
            '</div>'
        )

    @api.model
    def _panel_payload(self, values, status=None):
        pairing_phone = values.get('link_phone') or ''
        pairing_code = values.get('pairing_code') or ''
        status = status or {}
        message = values.get('status_message') or ''
        if status.get('last_error') and not values.get('status_connected'):
            message = f"{message} ({status['last_error']})".strip()
        return {
            'connected': values.get('status_connected', False),
            'connected_phone': values.get('status_phone') or '',
            'qr_pending': values.get('status_qr_pending', False),
            'message': message,
            'qr_data_url': values.get('qr_data_url') or '',
            'pairing_code': pairing_code,
            'pairing_code_formatted': self._format_pairing_code(pairing_code),
            'pairing_phone': pairing_phone,
            'link_mode': status.get('link_mode') or 'qr',
            'last_error': status.get('last_error') or '',
        }

    @api.model
    def panel_bootstrap(self, service_url, api_key):
        """Charge l'état Baileys sans effacer la session (évite les boucles de reconnexion)."""
        Baileys = self.env['sedana.baileys.client']
        status = Baileys.probe_status(service_url=service_url, api_key=api_key) or {}
        values = self._connection_values(service_url, api_key)
        return {'bootstrapped': False, 'success': True, **self._panel_payload(values, status)}

    @api.model
    def panel_fetch_state(self, service_url, api_key, link_phone='', link_mode='qr'):
        """RPC pour le composant OWL (sans id requis)."""
        Baileys = self.env['sedana.baileys.client']
        status = Baileys.probe_status(service_url=service_url, api_key=api_key) or {}
        if link_mode == 'qr' and status.get('link_mode') == 'pairing' and status.get('pairing_code'):
            values = {
                'status_connected': False,
                'status_phone': '',
                'status_qr_pending': False,
                'status_message': 'Code de liaison en attente — saisissez-le dans WhatsApp',
                'qr_data_url': '',
                'pairing_code': status.get('pairing_code') or '',
                'link_phone': link_phone or status.get('pairing_phone') or '',
            }
            return self._panel_payload(values, status)

        values = self._connection_values(service_url, api_key, link_phone)
        return self._panel_payload(values, status)

    @api.model
    def panel_reset_session(self, service_url, api_key):
        result = self.env['sedana.baileys.client'].reset_session(
            service_url=service_url,
            api_key=api_key,
        ) or {}
        if not result.get('success'):
            return {
                'success': False,
                'error': result.get('error') or 'Réinitialisation impossible',
            }
        values = self._connection_values(service_url, api_key)
        return {'success': True, **self._panel_payload(values)}

    @api.model
    def panel_request_pairing_code(self, service_url, api_key, link_phone):
        """RPC pour générer un code de liaison depuis le composant OWL."""
        if not link_phone:
            return {'success': False, 'error': 'Saisissez le numéro WhatsApp à lier.'}

        result = self.env['sedana.baileys.client'].request_pairing_code(
            link_phone,
            service_url=service_url,
            api_key=api_key,
        ) or {}

        if not result.get('pairing_code'):
            return {
                'success': False,
                'error': result.get('error') or 'Impossible de générer le code de liaison',
            }

        phone = result.get('phone') or link_phone
        display_phone = phone if str(phone).startswith('+') else f'+{phone}'
        values = {
            'status_connected': False,
            'status_phone': '',
            'status_qr_pending': False,
            'status_message': 'Code de liaison généré — saisissez-le dans WhatsApp',
            'qr_data_url': '',
            'qr_image': self._qr_html(None),
            'pairing_code': result['pairing_code'],
            'pairing_code_display': self._pairing_code_html(result['pairing_code'], display_phone),
            'link_phone': display_phone,
        }
        return {
            'success': True,
            **self._panel_payload(values, result),
        }

    @api.model
    def _connection_values(self, service_url, api_key, link_phone=''):
        Baileys = self.env['sedana.baileys.client']
        status = Baileys.probe_status(service_url=service_url, api_key=api_key) or {}

        if status.get('error') and not status.get('connected'):
            return {
                'status_connected': False,
                'status_phone': '',
                'status_qr_pending': False,
                'status_message': f"Service injoignable : {status.get('error')}",
                'qr_data_url': '',
                'qr_image': self._qr_html(None),
                'pairing_code': '',
                'pairing_code_display': self._pairing_code_html(None),
                'link_phone': link_phone,
            }

        connected = bool(status.get('connected'))
        qr_pending = bool(status.get('qr_pending'))
        phone = status.get('phone') or ''
        pairing_code = status.get('pairing_code') or ''
        pairing_phone = status.get('pairing_phone') or ''

        if connected:
            message = f'Connecté ({phone})' if phone else 'Connecté'
            return {
                'status_connected': True,
                'status_phone': phone,
                'status_qr_pending': False,
                'status_message': message,
                'qr_data_url': '',
                'qr_image': self._qr_html(None),
                'pairing_code': '',
                'pairing_code_display': self._pairing_code_html(None),
                'link_phone': link_phone or phone,
            }

        qr_data_url = None
        if qr_pending or status.get('has_qr'):
            qr = Baileys.probe_qr(service_url=service_url, api_key=api_key) or {}
            qr_data_url = qr.get('qr_data_url')

        if not pairing_code and status.get('pairing_pending'):
            pairing = Baileys.probe_pairing_code(service_url=service_url, api_key=api_key) or {}
            pairing_code = pairing.get('pairing_code') or pairing_code
            pairing_phone = pairing.get('phone') or pairing_phone

        if pairing_code:
            message = 'Code de liaison en attente — saisissez-le dans WhatsApp'
        elif qr_data_url or qr_pending:
            message = 'Scannez le QR code avec WhatsApp'
        else:
            message = 'En attente de connexion WhatsApp'

        return {
            'status_connected': False,
            'status_phone': '',
            'status_qr_pending': qr_pending or bool(qr_data_url),
            'status_message': message,
            'qr_data_url': qr_data_url or '',
            'qr_image': self._qr_html(qr_data_url),
            'pairing_code': pairing_code,
            'pairing_code_display': self._pairing_code_html(pairing_code, pairing_phone),
            'link_phone': link_phone or (f'+{pairing_phone}' if pairing_phone else ''),
        }

    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        config = self._load_config_defaults()
        res.update(config)
        res.update(self._connection_values(config['service_url'], config['api_key']))
        if not config['enabled']:
            res['status_message'] = (
                f"{res.get('status_message', '')} "
                '(WhatsApp désactivé — activez et enregistrez pour l’utiliser en production)'
            ).strip()
        return res

    def _notify(self, title, message, notif_type='success'):
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': title,
                'message': message,
                'type': notif_type,
                'sticky': False,
            },
        }

    def action_refresh_status(self):
        self.ensure_one()
        self.write(self._connection_values(self.service_url, self.api_key, self.link_phone))
        return self._notify('Statut actualisé', self.status_message)

    def action_request_pairing_code(self):
        self.ensure_one()
        if not self.link_phone:
            return self._notify(
                'Numéro requis',
                'Saisissez le numéro WhatsApp à lier (ex. +22890123456).',
                'warning',
            )

        result = self.env['sedana.baileys.client'].request_pairing_code(
            self.link_phone,
            service_url=self.service_url,
            api_key=self.api_key,
        ) or {}

        if result.get('pairing_code'):
            phone = result.get('phone') or self.link_phone
            self.write({
                'pairing_code': result['pairing_code'],
                'pairing_code_display': self._pairing_code_html(result['pairing_code'], phone),
                'status_message': 'Code de liaison généré — saisissez-le dans WhatsApp',
                'status_connected': False,
                'status_qr_pending': False,
            })
            return self._notify(
                'Code généré',
                'Ouvrez WhatsApp sur votre téléphone et saisissez ce code.',
            )

        error = result.get('error') or 'Impossible de générer le code de liaison'
        return self._notify('Erreur', error, 'danger')

    def action_save(self):
        self.ensure_one()
        ICP = self.env['ir.config_parameter'].sudo()
        ICP.set_param(f'{PARAM_PREFIX}enabled', str(self.enabled))
        ICP.set_param(f'{PARAM_PREFIX}service_url', (self.service_url or '').rstrip('/'))
        ICP.set_param(f'{PARAM_PREFIX}api_key', self.api_key or '')
        ICP.set_param(f'{PARAM_PREFIX}otp_required', str(self.otp_required))
        ICP.set_param(f'{PARAM_PREFIX}booking_url', (self.booking_url or '').rstrip('/'))
        ICP.set_param(f'{PARAM_PREFIX}payment_url', (self.payment_url or '').rstrip('/'))
        ICP.set_param(f'{PARAM_PREFIX}odoo_public_url', (self.odoo_public_url or '').rstrip('/'))
        if self.booking_token_secret:
            ICP.set_param(f'{PARAM_PREFIX}booking_token_secret', self.booking_token_secret)

        self.write(self._connection_values(self.service_url, self.api_key, self.link_phone))
        enabled_hint = '' if self.enabled else ' (WhatsApp reste désactivé pour le booking)'
        return self._notify(
            'Configuration enregistrée',
            f'Les paramètres WhatsApp Pro ont été mis à jour.{enabled_hint}',
        )