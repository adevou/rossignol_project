# -*- coding: utf-8 -*-
import json
import logging

from odoo import api, fields, models
from odoo.exceptions import ValidationError

_logger = logging.getLogger(__name__)

STEP_TYPE_META = {
    'start': {'label': 'Départ', 'icon': 'fa-play-circle', 'color': '#22c55e'},
    'menu': {'label': 'Menu', 'icon': 'fa-list-ol', 'color': '#3b82f6'},
    'message': {'label': 'Message', 'icon': 'fa-comment', 'color': '#6366f1'},
    'input': {'label': 'Saisie', 'icon': 'fa-keyboard-o', 'color': '#8b5cf6'},
    'condition': {'label': 'Condition', 'icon': 'fa-code-fork', 'color': '#f59e0b'},
    'action': {'label': 'Action', 'icon': 'fa-cog', 'color': '#ec4899'},
    'end': {'label': 'Fin', 'icon': 'fa-stop-circle', 'color': '#64748b'},
}

ACTION_CODES = [
    ('none', '- Aucune -'),
    ('show_tenant_intro', 'Accueil client'),
    ('show_tenant_menu', 'Menu numéroté'),
    ('start_booking', 'Démarrer réservation + OTP'),
    ('verify_otp', 'Vérifier code OTP'),
    ('fetch_salles', 'Lister salles (dynamique)'),
    ('fetch_dates', 'Lister dates (dynamique)'),
    ('fetch_times', 'Lister créneaux (dynamique)'),
    ('fetch_durations', 'Lister durées'),
    ('confirm_booking', 'Confirmer réservation'),
    ('show_salles_catalog', 'Catalogue salles (carrousel 360dialog)'),
    ('follow_reservation', 'Suivi réservation'),
    ('start_payment', 'Lien paiement Mobile Money'),
    ('send_venue_location', 'Venir - demande GPS client → durée OSRM → carte Rossignol'),
    ('release_to_hub', 'Retour menu SEDANA PLUS'),
    ('custom', 'Personnalisé (Python)'),
]


class SedanaWaFlow(models.Model):
    _name = 'sedana.wa.flow'
    _description = 'Parcours WhatsApp'
    _order = 'sequence, name'

    name = fields.Char(required=True, translate=True)
    code = fields.Char(required=True, index=True)
    description = fields.Text(translate=True)
    active = fields.Boolean(default=True)
    sequence = fields.Integer(default=10)
    version = fields.Char(default='1.0.0')
    client_code = fields.Char(
        string='Code client',
        default='ROSSIGNOL',
        help='Code tenant/client (ex. ROSSIGNOL).',
    )
    is_published = fields.Boolean(
        string='Publié',
        default=False,
        help='Si activé, le moteur de flow peut utiliser cette définition.',
    )
    use_flow_engine = fields.Boolean(
        string='Moteur flow actif',
        default=False,
        help='Remplace le routage hardcodé du bot par l\'interpréteur de flow.',
    )
    session_state_key = fields.Char(
        string='Clé état session',
        help='Correspondance avec sedana.whatsapp.session.state (ex. choose_salle).',
    )
    step_ids = fields.One2many(
        'sedana.wa.flow.step', 'flow_id', string='Étapes', copy=True,
    )
    transition_ids = fields.One2many(
        'sedana.wa.flow.transition', 'flow_id', string='Transitions', copy=True,
    )
    step_count = fields.Integer(compute='_compute_counts')
    transition_count = fields.Integer(compute='_compute_counts')
    validation_notes = fields.Text(readonly=True)

    _sql_constraints = [
        ('code_unique', 'unique(code)', 'Le code du parcours doit être unique.'),
    ]

    @api.depends('step_ids', 'transition_ids')
    def _compute_counts(self):
        for flow in self:
            flow.step_count = len(flow.step_ids)
            flow.transition_count = len(flow.transition_ids)

    @api.constrains('is_published', 'client_code')
    def _check_single_published_per_client(self):
        for flow in self.filtered('is_published'):
            dup = self.search([
                ('id', '!=', flow.id),
                ('client_code', '=', flow.client_code),
                ('is_published', '=', True),
            ], limit=1)
            if dup:
                raise ValidationError(
                    f'Un seul parcours publié par client. '
                    f'« {dup.name} » est déjà publié pour {flow.client_code}.'
                )

    @api.model
    def _migrate_disable_flow_engine(self):
        """Désactive le moteur flow en prod jusqu'à validation complète."""
        flows = self.sudo().search([('code', '=', 'ROSSIGNOL_MAIN')])
        if flows:
            flows.write({'use_flow_engine': False})
            _logger.info(
                'Migration flow : use_flow_engine désactivé pour %s',
                ', '.join(flows.mapped('code')),
            )

    @api.model
    def _migrate_menu_location_option(self):
        """Menu 4 = localisation, 5 = paiement + étape flow venue."""
        Flow = self.sudo()
        flow = Flow.search([('code', '=', 'ROSSIGNOL_MAIN')], limit=1)
        if not flow:
            return
        menu_body = (
            '*Menu Rossignol Karaoké*\n'
            '*1* -- Réserver une salle\n'
            '*2* -- Voir les salles\n'
            '*3* -- Suivre ma réservation\n'
            '*4* -- Venir à Rossignol (localisation)\n'
            '*5* -- Payer\n'
            '*0* -- Menu SEDANA PLUS'
        )
        Outbound = self.env['sedana.wa.flow.outbound'].sudo()
        menu_out = Outbound.search([
            ('step_id.flow_id', '=', flow.id),
            ('step_id.key', '=', 'tenant_menu'),
            ('lang', '=', 'fr'),
        ], limit=1)
        if menu_out:
            menu_out.write({'body': menu_body})

        Step = self.env['sedana.wa.flow.step'].sudo()
        Transition = self.env['sedana.wa.flow.transition'].sudo()
        menu_step = Step.search([
            ('flow_id', '=', flow.id),
            ('key', '=', 'tenant_menu'),
        ], limit=1)
        if not menu_step:
            return

        venue_step = Step.search([
            ('flow_id', '=', flow.id),
            ('key', '=', 'venue_location'),
        ], limit=1)
        if not venue_step:
            venue_step = Step.create({
                'flow_id': flow.id,
                'key': 'venue_location',
                'name': 'Venir à Rossignol',
                'step_type': 'action',
                'session_state': 'awaiting_user_location',
                'action_code': 'send_venue_location',
                'pos_x': 920,
                'pos_y': 840,
                'wait_for_input': True,
            })
        else:
            venue_step.write({
                'session_state': 'awaiting_user_location',
                'wait_for_input': True,
            })

        payment_step = Step.search([
            ('flow_id', '=', flow.id),
            ('key', '=', 'payment'),
        ], limit=1)
        pay_trans = Transition.search([
            ('flow_id', '=', flow.id),
            ('from_step_id', '=', menu_step.id),
            ('trigger_type', '=', 'digit'),
            ('trigger_value', 'in', ('4', '5')),
            ('to_step_id', '=', payment_step.id if payment_step else False),
        ], limit=1) if payment_step else Transition.browse()
        if pay_trans:
            pay_trans.write({
                'trigger_value': '5',
                'label': '5 Payer',
                'sequence': 50,
            })

        venue_trans = Transition.search([
            ('flow_id', '=', flow.id),
            ('from_step_id', '=', menu_step.id),
            ('trigger_value', '=', '4'),
            ('to_step_id', '=', venue_step.id),
        ], limit=1)
        if not venue_trans:
            Transition.create({
                'flow_id': flow.id,
                'from_step_id': menu_step.id,
                'to_step_id': venue_step.id,
                'label': '4 Venir',
                'trigger_type': 'digit',
                'trigger_value': '4',
                'sequence': 40,
            })

        Transition.search([
            ('flow_id', '=', flow.id),
            ('from_step_id', '=', venue_step.id),
            ('trigger_type', '=', 'action_ok'),
        ]).unlink()

    @api.model
    def get_step_type_catalog(self):
        return [
            {'type': key, **meta}
            for key, meta in STEP_TYPE_META.items()
        ]

    @api.model
    def get_action_catalog(self):
        return [{'code': code, 'label': label} for code, label in ACTION_CODES]

    @api.model
    def get_session_state_catalog(self):
        Session = self.env['sedana.whatsapp.session']
        return [
            {'value': code, 'label': label}
            for code, label in Session.STATES
        ]

    @api.model
    def get_trigger_type_catalog(self):
        Transition = self.env['sedana.wa.flow.transition']
        return [
            {'value': val, 'label': label}
            for val, label in Transition._fields['trigger_type'].selection
        ]

    def _get_flow_client(self):
        self.ensure_one()
        Client = self.env['sedana.whatsapp.client'].sudo()
        client = Client.search([
            ('code', '=', (self.client_code or 'ROSSIGNOL').strip().upper()),
            ('active', '=', True),
        ], limit=1)
        if not client:
            client = Client.get_local()
        return client

    def _serialize_client_venue(self, client):
        if not client:
            return {
                'client_id': False,
                'code': self.client_code or 'ROSSIGNOL',
                'name': '',
                'venue_latitude': 0,
                'venue_longitude': 0,
                'venue_address': '',
                'venue_maps_url': '',
            }
        return client.get_venue_editor_data()

    def _save_client_venue(self, venue_data):
        if not isinstance(venue_data, dict):
            return
        client = self._get_flow_client()
        if not client:
            return
        vals = {}
        for key in (
            'venue_latitude', 'venue_longitude', 'venue_address', 'venue_maps_url',
        ):
            if key in venue_data:
                vals[key] = venue_data[key]
        if 'venue_latitude' in vals or 'venue_longitude' in vals:
            try:
                vals['venue_latitude'] = float(vals.get('venue_latitude') or 0)
                vals['venue_longitude'] = float(vals.get('venue_longitude') or 0)
            except (TypeError, ValueError):
                raise ValidationError('Coordonnées GPS invalides.')
        if vals:
            client.write(vals)

    def preview_travel_duration(self, origin_lat, origin_lng, lang='fr'):
        """Test OSRM depuis l'éditeur de parcours (menu 4)."""
        self.ensure_one()
        client = self._get_flow_client()
        if not client or not client.venue_latitude or not client.venue_longitude:
            return {
                'ok': False,
                'error': 'Coordonnées établissement non configurées.',
            }
        Travel = self.env['sedana.whatsapp.travel'].sudo()
        try:
            o_lat, o_lng = float(origin_lat), float(origin_lng)
        except (TypeError, ValueError):
            return {'ok': False, 'error': 'Coordonnées de départ invalides.'}
        seconds = Travel.driving_duration_seconds(
            o_lat, o_lng, client.venue_latitude, client.venue_longitude,
        )
        duration_text = Travel.format_duration(seconds, lang) if seconds else ''
        maps_url = (
            f'https://www.google.com/maps/dir/?api=1'
            f'&origin={o_lat},{o_lng}'
            f'&destination={client.venue_latitude},{client.venue_longitude}'
        )
        return {
            'ok': True,
            'duration_seconds': seconds,
            'duration_text': duration_text,
            'destination_name': client.name,
            'destination_address': client.venue_address or '',
            'maps_url': maps_url,
        }

    def _serialize_step(self, step):
        return {
            'id': step.id,
            'key': step.key,
            'name': step.name,
            'step_type': step.step_type,
            'session_state': step.session_state or '',
            'action_code': step.action_code or 'none',
            'pos_x': step.pos_x,
            'pos_y': step.pos_y,
            'notes': step.notes or '',
            'input_mode': step.input_mode or 'text',
            'wait_for_input': step.wait_for_input,
            'outbound_ids': [
                {
                    'id': msg.id,
                    'sequence': msg.sequence,
                    'lang': msg.lang or '',
                    'msg_type': msg.msg_type,
                    'body': msg.body or '',
                    'buttons_json': msg.buttons_json or '[]',
                    'cta_url': msg.cta_url or '',
                    'cta_label': msg.cta_label or '',
                    'image_url': msg.image_url or '',
                    'caption': msg.caption or '',
                    'carousel_json': msg.carousel_json or '[]',
                    'location_latitude': msg.location_latitude,
                    'location_longitude': msg.location_longitude,
                    'location_name': msg.location_name or '',
                    'location_address': msg.location_address or '',
                }
                for msg in step.outbound_ids.sorted('sequence')
            ],
        }

    def _serialize_transition(self, transition):
        return {
            'id': transition.id,
            'from_step_id': transition.from_step_id.id,
            'to_step_id': transition.to_step_id.id,
            'label': transition.label or '',
            'trigger_type': transition.trigger_type,
            'trigger_value': transition.trigger_value or '',
            'condition_expr': transition.condition_expr or '',
            'branch': transition.branch or 'default',
            'sequence': transition.sequence,
        }

    def get_editor_data(self):
        self.ensure_one()
        client = self._get_flow_client()
        return {
            'flow': {
                'id': self.id,
                'name': self.name,
                'code': self.code,
                'client_code': self.client_code,
                'version': self.version,
                'is_published': self.is_published,
                'use_flow_engine': self.use_flow_engine,
            },
            'step_types': self.get_step_type_catalog(),
            'action_codes': self.get_action_catalog(),
            'session_states': self.get_session_state_catalog(),
            'trigger_types': self.get_trigger_type_catalog(),
            'client_venue': self._serialize_client_venue(client),
            'steps': [self._serialize_step(s) for s in self.step_ids],
            'transitions': [self._serialize_transition(t) for t in self.transition_ids],
        }

    def save_editor_data(self, payload):
        """Persist canvas layout, steps, transitions and outbound messages."""
        self.ensure_one()
        if not isinstance(payload, dict):
            raise ValidationError('Payload invalide.')

        Step = self.env['sedana.wa.flow.step'].sudo()
        Transition = self.env['sedana.wa.flow.transition'].sudo()
        Outbound = self.env['sedana.wa.flow.outbound'].sudo()

        steps_data = payload.get('steps') or []
        transitions_data = payload.get('transitions') or []
        flow_meta = payload.get('flow') or {}

        if flow_meta:
            self.write({
                k: flow_meta[k]
                for k in ('name', 'version', 'is_published', 'use_flow_engine')
                if k in flow_meta
            })

        client_venue = payload.get('client_venue')
        if client_venue:
            self._save_client_venue(client_venue)

        existing_steps = {s.id: s for s in self.step_ids}
        kept_step_ids = set()
        id_map = {}

        for raw in steps_data:
            step_vals = {
                'flow_id': self.id,
                'key': (raw.get('key') or 'step').strip(),
                'name': raw.get('name') or 'Étape',
                'step_type': raw.get('step_type') or 'message',
                'session_state': raw.get('session_state') or False,
                'action_code': raw.get('action_code') or 'none',
                'pos_x': float(raw.get('pos_x') or 0),
                'pos_y': float(raw.get('pos_y') or 0),
                'notes': raw.get('notes') or False,
                'input_mode': raw.get('input_mode') or 'text',
                'wait_for_input': bool(raw.get('wait_for_input', True)),
            }
            raw_id = raw.get('id')
            if raw_id and isinstance(raw_id, int) and raw_id > 0 and raw_id in existing_steps:
                step = existing_steps[raw_id]
                step.write(step_vals)
            else:
                step = Step.create(step_vals)
            if raw_id is not None:
                id_map[raw_id] = step
            kept_step_ids.add(step.id)

            outbound_by_id = {m.id: m for m in step.outbound_ids}
            kept_msg_ids = set()
            for msg_raw in raw.get('outbound_ids') or []:
                msg_vals = {
                    'step_id': step.id,
                    'sequence': int(msg_raw.get('sequence') or 10),
                    'lang': msg_raw.get('lang') or False,
                    'msg_type': msg_raw.get('msg_type') or 'text',
                    'body': msg_raw.get('body') or '',
                    'buttons_json': msg_raw.get('buttons_json') or '[]',
                    'cta_url': msg_raw.get('cta_url') or False,
                    'cta_label': msg_raw.get('cta_label') or False,
                    'image_url': msg_raw.get('image_url') or False,
                    'caption': msg_raw.get('caption') or False,
                    'carousel_json': msg_raw.get('carousel_json') or '[]',
                    'location_latitude': float(msg_raw.get('location_latitude') or 0),
                    'location_longitude': float(msg_raw.get('location_longitude') or 0),
                    'location_name': msg_raw.get('location_name') or False,
                    'location_address': msg_raw.get('location_address') or False,
                }
                msg_id = msg_raw.get('id')
                if msg_id and msg_id in outbound_by_id:
                    outbound_by_id[msg_id].write(msg_vals)
                    kept_msg_ids.add(msg_id)
                else:
                    msg = Outbound.create(msg_vals)
                    kept_msg_ids.add(msg.id)
            (step.outbound_ids - Outbound.browse(list(kept_msg_ids))).unlink()

        (self.step_ids - Step.browse(list(kept_step_ids))).unlink()

        step_map = {s.id: s for s in self.step_ids}
        step_map.update(id_map)

        existing_trans = {t.id: t for t in self.transition_ids}
        kept_trans_ids = set()
        for raw in transitions_data:
            from_id = raw.get('from_step_id')
            to_id = raw.get('to_step_id')
            from_step = step_map.get(from_id)
            to_step = step_map.get(to_id)
            if not from_step or not to_step:
                continue
            trans_vals = {
                'flow_id': self.id,
                'from_step_id': from_step.id,
                'to_step_id': to_step.id,
                'label': raw.get('label') or '',
                'trigger_type': raw.get('trigger_type') or 'any',
                'trigger_value': raw.get('trigger_value') or '',
                'condition_expr': raw.get('condition_expr') or '',
                'branch': raw.get('branch') or 'default',
                'sequence': int(raw.get('sequence') or 10),
            }
            trans_id = raw.get('id')
            if trans_id and trans_id in existing_trans:
                existing_trans[trans_id].write(trans_vals)
                kept_trans_ids.add(trans_id)
            else:
                trans = Transition.create(trans_vals)
                kept_trans_ids.add(trans.id)

        (self.transition_ids - Transition.browse(list(kept_trans_ids))).unlink()
        self.validate_flow()
        return self.get_editor_data()

    def validate_flow(self):
        self.ensure_one()
        notes = []
        starts = self.step_ids.filtered(lambda s: s.step_type == 'start')
        if not starts:
            notes.append('⚠ Aucun nœud « Départ ».')
        elif len(starts) > 1:
            notes.append('⚠ Plusieurs nœuds « Départ » détectés.')
        ends = self.step_ids.filtered(lambda s: s.step_type == 'end')
        if not ends:
            notes.append('ℹ Aucun nœud « Fin » explicite.')

        reachable = set()
        if starts:
            queue = list(starts.ids)
            trans_by_from = {}
            for t in self.transition_ids:
                trans_by_from.setdefault(t.from_step_id.id, []).append(t.to_step_id.id)
            while queue:
                sid = queue.pop(0)
                if sid in reachable:
                    continue
                reachable.add(sid)
                queue.extend(trans_by_from.get(sid, []))

        orphan = self.step_ids.filtered(lambda s: s.id not in reachable and s.step_type != 'start')
        if orphan:
            notes.append(
                '⚠ Étapes non atteignables : ' + ', '.join(orphan.mapped('name'))
            )

        for step in self.step_ids.filtered(lambda s: s.step_type in ('menu', 'input')):
            out_count = len(self.transition_ids.filtered(lambda t: t.from_step_id == step))
            if not out_count and step.step_type == 'menu':
                notes.append(f'⚠ Menu « {step.name} » sans transition sortante.')

        self.validation_notes = '\n'.join(notes) if notes else '✓ Parcours valide.'
        return {'valid': not any(n.startswith('⚠') for n in notes), 'notes': self.validation_notes}

    def action_open_visual_editor(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.client',
            'tag': 'sedana_whatsapp_flow_editor',
            'name': f'Éditeur - {self.name}',
            'params': {
                'flow_id': self.id,
            },
            'context': {
                'active_id': self.id,
                'active_model': 'sedana.wa.flow',
            },
        }

    def export_flow_json(self):
        self.ensure_one()
        return json.dumps(self.get_editor_data(), ensure_ascii=False, indent=2)

    @api.model
    def get_public_flow_steps(self, client_code='ROSSIGNOL'):
        """Étapes menu pour l'API /api/v1/whatsapp/entry et le frontend."""
        flow = self.search([
            ('client_code', '=', client_code),
            ('active', '=', True),
            ('is_published', '=', True),
        ], limit=1)
        if not flow:
            return []
        menu = flow.step_ids.filtered(lambda s: s.step_type == 'menu' and s.key == 'tenant_menu')
        if not menu:
            menu = flow.step_ids.filtered(lambda s: s.step_type == 'menu')[:1]
        if not menu:
            return []
        steps = []
        for trans in flow.transition_ids.filtered(
            lambda t: t.from_step_id == menu
        ).sorted('sequence'):
            target = trans.to_step_id
            label = trans.label or target.name
            number = trans.trigger_value or str(len(steps) + 1)
            clean_label = label
            if label and label[0].isdigit() and ' ' in label:
                clean_label = label.split(' ', 1)[1]
            steps.append({
                'number': number,
                'label': clean_label,
                'description': (target.notes or '').strip() or target.name,
            })
        return steps