# -*- coding: utf-8 -*-
"""
Interpréteur de parcours WhatsApp - branché sur sedana.whatsapp.bot
quand sedana.wa.flow.use_flow_engine est activé.
"""
import logging
import re

from odoo import api, models

_logger = logging.getLogger(__name__)

# Commandes gérées par le bot classique (annulation, menu, OTP…)
GLOBAL_BYPASS_COMMANDS = frozenset({
    'annuler', 'cancel', 'stop', 'quit',
    'menu', 'aide', 'help', 'demarrer', 'démarrer', 'start', 'commencer',
    'plus', 'global menu',
})

BOOKING_STATE_HANDLERS = (
    'awaiting_otp', 'choose_salle', 'choose_date', 'choose_time',
    'choose_duration', 'choose_persons', 'choose_name', 'recap',
    'awaiting_payment', 'payment_pending', 'follow_reservation',
)


class SedanaWaFlowEngine(models.AbstractModel):
    _name = 'sedana.wa.flow.engine'
    _description = 'Moteur d\'interprétation des parcours WhatsApp'

    @api.model
    def get_active_flow(self, client_code='ROSSIGNOL'):
        Flow = self.env['sedana.wa.flow'].sudo()
        return Flow.search([
            ('client_code', '=', client_code),
            ('active', '=', True),
            ('is_published', '=', True),
            ('use_flow_engine', '=', True),
        ], limit=1)

    @api.model
    def _match_trigger(self, transition, body, body_lower):
        ttype = transition.trigger_type
        value = (transition.trigger_value or '').strip()
        if ttype == 'any':
            return True
        if ttype == 'default':
            return True
        if ttype == 'digit':
            return body.strip() == value
        if ttype == 'keyword':
            return body_lower == value.lower() or body_lower.startswith(value.lower() + ' ')
        if ttype == 'regex' and value:
            return bool(re.search(value, body, re.IGNORECASE))
        return False

    @api.model
    def _eval_condition(self, expr, session):
        expr = (expr or '').strip()
        if not expr:
            return True
        if expr == 'has_reservation':
            return bool(session.reservation_id)
        if expr.startswith('state=='):
            want = expr.split('==', 1)[1].strip()
            return session.state == want
        if expr.startswith('lang=='):
            want = expr.split('==', 1)[1].strip()
            return session.effective_lang() == want
        return True

    @api.model
    def _resolve_step(self, flow, session):
        if not flow or not session:
            return self.env['sedana.wa.flow.step']
        Step = self.env['sedana.wa.flow.step'].sudo()
        if session.flow_step_id:
            step = session.flow_step_id
            if step.exists() and step.flow_id == flow:
                return step
        state = session.state
        if state:
            found = Step.search([
                ('flow_id', '=', flow.id),
                ('session_state', '=', state),
            ], limit=1)
            if found:
                return found
        return Step.search([
            ('flow_id', '=', flow.id),
            ('step_type', '=', 'start'),
        ], limit=1)

    @api.model
    def _sync_flow_step_from_session(self, session, flow):
        if not flow or not session.state:
            return
        step = self.env['sedana.wa.flow.step'].sudo().search([
            ('flow_id', '=', flow.id),
            ('session_state', '=', session.state),
        ], limit=1)
        if step:
            session.write({'flow_step_id': step.id})

    @api.model
    def _run_action(self, step, session, client, body):
        Bot = self.env['sedana.whatsapp.bot'].sudo()
        code = step.action_code
        if not code or code == 'none':
            return {'ok': True, 'messages': []}
        dispatch = {
            'show_tenant_intro': lambda: [
                Bot._msg_text(Bot._tenant_intro_text(client, lang=Bot._lang(session))),
            ],
            'show_tenant_menu': lambda: [
                Bot._msg_text(Bot._tenant_numbered_menu_text(client, lang=Bot._lang(session))),
            ],
            'start_booking': lambda: Bot._start_booking_from_flow(session),
            'verify_otp': lambda: Bot._handle_awaiting_otp(session, body),
            'show_salles_catalog': lambda: Bot._salles_list_messages(client),
            'fetch_salles': lambda: Bot._step_choose_salle(session),
            'fetch_dates': lambda: Bot._step_choose_date(session),
            'fetch_times': lambda: Bot._step_choose_time(session),
            'fetch_durations': lambda: Bot._step_choose_duration(session),
            'confirm_booking': lambda: Bot._handle_recap(session, body),
            'follow_reservation': lambda: Bot._start_follow_reservation(session, client),
            'start_payment': lambda: Bot._handle_pay_command(session, client, body),
            'send_venue_location': lambda: Bot._venue_location_request_messages(
                client, lang=Bot._lang(session), session=session,
            ),
            'release_to_hub': lambda: Bot._flow_release_to_hub(session),
        }
        handler = dispatch.get(code)
        if not handler:
            return {'ok': True, 'messages': []}
        try:
            messages = handler()
            if messages is None:
                messages = []
            return {'ok': True, 'messages': messages}
        except Exception as exc:
            _logger.exception('Flow action %s failed', code)
            return {'ok': False, 'messages': [Bot._msg_text(str(exc))]}

    @api.model
    def _outbound_for_step(self, step, lang):
        Outbound = self.env['sedana.wa.flow.outbound'].sudo()
        msgs = step.outbound_ids.sorted('sequence')
        picked = msgs.filtered(lambda m: not m.lang or m.lang == lang)
        if not picked:
            picked = msgs
        return [m.to_bot_payload() for m in picked]

    @api.model
    def _advance_after_action(self, step, session, flow, transitions, result, lang):
        """Avance automatiquement après une action sans attente utilisateur."""
        messages = list(result.get('messages') or [])
        if step.wait_for_input:
            return messages
        ok_trans = transitions.filtered(
            lambda t: t.trigger_type == ('action_ok' if result.get('ok') else 'action_fail')
        )
        if not ok_trans:
            return messages
        next_step = ok_trans[0].to_step_id
        session.write({
            'flow_step_id': next_step.id,
            'state': next_step.session_state or session.state,
        })
        messages.extend(self._outbound_for_step(next_step, lang))
        if next_step.action_code and next_step.action_code != 'none' and not next_step.wait_for_input:
            sub = self._run_action(next_step, session, session.get_client(), '')
            messages.extend(sub.get('messages') or [])
        return messages

    @api.model
    def _dispatch_booking_handler(self, session, body, client, flow):
        """Délègue la saisie utilisateur au bot métier existant."""
        Bot = self.env['sedana.whatsapp.bot'].sudo()
        state = session.state
        handlers = {
            'awaiting_otp': Bot._handle_awaiting_otp,
            'choose_salle': Bot._handle_choose_salle,
            'choose_date': Bot._handle_choose_date,
            'choose_time': Bot._handle_choose_time,
            'choose_duration': Bot._handle_choose_duration,
            'choose_persons': Bot._handle_choose_persons,
            'choose_name': Bot._handle_choose_name,
            'recap': Bot._handle_recap,
            'awaiting_payment': Bot._handle_awaiting_payment,
            'payment_pending': Bot._handle_awaiting_payment,
            'follow_reservation': lambda s, b: Bot._handle_follow_reservation_choice(s, b, client),
        }
        handler = handlers.get(state)
        if not handler:
            return None
        result = handler(session, body)
        self._sync_flow_step_from_session(session, flow)
        return result

    @api.model
    def handle(self, session, body, client):
        """Point d'entrée : retourne une liste de messages bot ou None si non géré."""
        flow = self.get_active_flow(client.code if client else 'ROSSIGNOL')
        if not flow:
            return None

        if session.state == 'awaiting_user_location':
            return None

        body_lower = (body or '').strip().lower()
        if (
            body_lower in GLOBAL_BYPASS_COMMANDS
            or body_lower.startswith('code ')
            or body_lower.startswith('otp ')
            or body_lower in ('salles', 'salle', 'rooms')
        ):
            return None

        step = self._resolve_step(flow, session)
        if not step:
            return None

        Transition = self.env['sedana.wa.flow.transition'].sudo()
        transitions = Transition.search([
            ('flow_id', '=', flow.id),
            ('from_step_id', '=', step.id),
        ], order='sequence, id')

        lang = session.effective_lang() if session else 'fr'
        messages = []
        step_entered = session.flow_step_id != step.id

        if step_entered:
            session.write({'flow_step_id': step.id})
            if step.action_code and step.action_code != 'none':
                result = self._run_action(step, session, client, body)
                return self._advance_after_action(
                    step, session, flow, transitions, result, lang,
                )

        if step.wait_for_input and step.session_state in BOOKING_STATE_HANDLERS:
            return self._dispatch_booking_handler(session, body, client, flow)

        matched = self.env['sedana.wa.flow.transition']
        for trans in transitions:
            if not self._eval_condition(trans.condition_expr, session):
                continue
            if self._match_trigger(trans, body or '', body_lower):
                matched = trans
                break

        if not matched:
            return None

        next_step = matched.to_step_id
        session.write({
            'flow_step_id': next_step.id,
            'state': next_step.session_state or session.state,
        })
        if next_step.action_code and next_step.action_code != 'none':
            result = self._run_action(next_step, session, client, body)
            messages.extend(result.get('messages') or [])
            if not next_step.wait_for_input:
                next_trans = Transition.search([
                    ('flow_id', '=', flow.id),
                    ('from_step_id', '=', next_step.id),
                ], order='sequence, id')
                return self._advance_after_action(
                    next_step, session, flow, next_trans, result, lang,
                )
        messages.extend(self._outbound_for_step(next_step, lang))
        return messages