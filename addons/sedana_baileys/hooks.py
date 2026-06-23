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

    try:
        from odoo.addons.sedana_paygate.hooks import post_init_hook as paygate_post_init
        paygate_post_init(cr, registry)
    except ImportError:
        _logger.debug('sedana_paygate non installé — skip sync PayGate')