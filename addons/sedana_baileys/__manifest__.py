# -*- coding: utf-8 -*-
{
    'name': 'SEDANA WhatsApp Pro',
    'version': '16.0.4.22.0',
    'category': 'SEDANA/Marketing',
    'summary': 'WhatsApp Pro - OTP, notifications et assistant réservation',
    'description': """
        Intégration WhatsApp pour LikOS / Rossignol Booking
        ===================================================

        - Connexion WhatsApp Pro via microservice Node.js
        - OTP SMS (SEED) ou WhatsApp avant réservation
        - Session de booking sécurisée (jeton signé)
        - Notifications transactionnelles WhatsApp
        - Bot WhatsApp (réservation guidée)
    """,
    'author': 'SEDANA',
    'website': 'https://sedana.tg',
    'license': 'LGPL-3',
    'depends': [
        'base',
        'web',
        'rossignol_booking',
        'sedana_paygate',
    ],
    'data': [
        'security/security.xml',
        'security/ir.model.access.csv',
        'data/sequence_data.xml',
        'data/config_data.xml',
        'data/whatsapp_client_data.xml',
        'data/migrate_hub_api_keys.xml',
        'data/migrate_clear_cloud_key.xml',
        'data/migrate_plus_otp.xml',
        'data/migrate_fix_hub_config.xml',
        'data/migrate_hub_otp_url.xml',
        'data/migrate_hub_payment.xml',
        'data/migrate_hub_payment_advanced.xml',
        'data/migrate_disable_proactive.xml',
        'data/migrate_rossignol_venue.xml',
        'data/cron_data.xml',
        'views/baileys_settings_views.xml',
        'views/whatsapp_client_views.xml',
        'views/otp_views.xml',
        'views/menu_views.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'sedana_baileys/static/src/baileys_link_panel/baileys_link_panel.scss',
            'sedana_baileys/static/src/baileys_link_panel/baileys_link_panel.xml',
            'sedana_baileys/static/src/baileys_link_panel/baileys_link_panel.js',
        ],
    },
    'installable': True,
    'application': True,
    'auto_install': False,
    'post_init_hook': 'post_init_hook',
    'external_dependencies': {
        'python': ['Pillow'],
    },
}