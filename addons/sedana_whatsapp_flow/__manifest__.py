# -*- coding: utf-8 -*-
{
    'name': 'SEDANA WhatsApp Flow Editor',
    'version': '16.0.1.0.12',
    'category': 'SEDANA/Marketing',
    'summary': 'Éditeur visuel OWL des parcours WhatsApp (bot Rossignol)',
    'description': 'Éditeur OWL des parcours WhatsApp : nœuds déplaçables, transitions, conditions et messages sortants.',
    'author': 'SEDANA',
    'website': 'https://sedana.tg',
    'license': 'LGPL-3',
    'depends': [
        'web',
        'sedana_baileys',
    ],
    'data': [
        'security/security.xml',
        'security/ir.model.access.csv',
        'data/rossignol_flow_data.xml',
        'data/migrate_disable_flow_engine.xml',
        'data/migrate_choice_format.xml',
        'data/migrate_menu_location.xml',
        'data/migrate_fix_venue_flow.xml',
        'views/wa_flow_views.xml',
        'views/menu_views.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'sedana_whatsapp_flow/static/src/flow_editor/flow_editor.scss',
            'sedana_whatsapp_flow/static/src/flow_editor/flow_editor.xml',
            'sedana_whatsapp_flow/static/src/flow_editor/flow_editor.js',
        ],
    },
    'installable': True,
    'application': False,
}