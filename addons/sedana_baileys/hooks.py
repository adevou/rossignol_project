# -*- coding: utf-8 -*-
import logging
import os

_logger = logging.getLogger(__name__)

PARAM_PREFIX = 'sedana_baileys.'

URL_SYNC = (
    ('payment_url', 'BOOKING_PAYMENT_URL', 'https://rossignol.sedana.cc/paiement'),
    ('booking_url', 'BOOKING_PUBLIC_URL', 'https://rossignol.sedana.cc/reservation'),
    ('odoo_public_url', 'ODOO_PUBLIC_URL', 'https://api-rossignol.sedana.cc'),
)


def _is_local(url):
    u = (url or '').lower()
    return 'localhost' in u or '127.0.0.1' in u


def post_init_hook(cr, registry):
    """Remplace les URLs localhost en base par les variables d'environnement / tunnel."""
    from odoo import api, SUPERUSER_ID

    env = api.Environment(cr, SUPERUSER_ID, {})
    ICP = env['ir.config_parameter'].sudo()

    for key, env_key, fallback in URL_SYNC:
        icp_key = f'{PARAM_PREFIX}{key}'
        current = (ICP.get_param(icp_key) or '').strip()
        env_val = (os.environ.get(env_key) or '').strip().rstrip('/')
        target = env_val or fallback
        if _is_local(current) or not current:
            ICP.set_param(icp_key, target)
            _logger.info('URL publique %s → %s', key, target)

    provider = (os.environ.get('WHATSAPP_PROVIDER', '') or '').strip().lower()
    if provider == 'wa_hub' or not provider:
        ICP.set_param(f'{PARAM_PREFIX}whatsapp_provider', 'wa_hub')
        ICP.set_param(f'{PARAM_PREFIX}cloud_enabled', 'false')
        ICP.set_param(f'{PARAM_PREFIX}cloud_api_key', '')

    hub_url = (os.environ.get('WA_HUB_API_URL') or '').strip().rstrip('/')
    if hub_url:
        ICP.set_param(f'{PARAM_PREFIX}hub_api_url', hub_url)
    hub_tenant = (os.environ.get('WA_HUB_TENANT_CODE') or '').strip().upper()
    if hub_tenant:
        ICP.set_param(f'{PARAM_PREFIX}hub_tenant_code', hub_tenant)

    hub_key = (os.environ.get('ROSSIGNOL_BACKEND_API_KEY', '') or '').strip()
    if hub_key:
        ICP.set_param(f'{PARAM_PREFIX}hub_api_key', hub_key)
    plus_web = (os.environ.get('PLUS_OTP_WEB_URL') or os.environ.get('PUBLIC_FRONTEND_URL') or '').strip().rstrip('/')
    if plus_web:
        ICP.set_param(f'{PARAM_PREFIX}plus_otp_web_url', plus_web)

    try:
        Client = env['sedana.whatsapp.client']
        Client.sync_hub_api_key()
        Client._migrate_legacy_hub_api_key()
        Client.sync_urls_from_config()
    except KeyError:
        _logger.debug('sedana.whatsapp.client non installé - skip sync client')

    try:
        env['sedana.whatsapp.hub.client'].fetch_plus_otp_subscription()
        env['sedana.whatsapp.hub.client'].fetch_plus_payment_subscription()
    except KeyError:
        _logger.debug('Hub client indisponible - OTP PLUS en configuration locale')

    try:
        from odoo.addons.sedana_paygate.hooks import post_init_hook as paygate_post_init
        paygate_post_init(cr, registry)
    except ImportError:
        _logger.debug('sedana_paygate non installé - skip sync PayGate')