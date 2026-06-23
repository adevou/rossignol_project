# -*- coding: utf-8 -*-
import json
import logging
import urllib.error
import urllib.request

from odoo import api, models

_logger = logging.getLogger(__name__)

GLOBAL_MENU_KEYWORDS = frozenset({
    'global menu', 'global', 'menu global', 'sedana menu',
})


class WhatsAppRouter(models.AbstractModel):
    _name = 'sedana.whatsapp.router'
    _description = 'Routeur hub WhatsApp SEDANA'

    @api.model
    def _hub_config(self):
        ICP = self.env['ir.config_parameter'].sudo()
        return {
            'hub_mode': ICP.get_param('sedana_whatsapp.hub_mode', 'local'),
            'global_menu_keyword': ICP.get_param(
                'sedana_whatsapp.global_menu_keyword', 'GLOBAL MENU',
            ),
        }

    @api.model
    def route_inbound(self, phone, text, channel='cloud', jid=None, message_id=None, raw=None):
        """Point d'entrée hub — webhook Cloud/Baileys."""
        Log = self.env['sedana.whatsapp.message.log'].sudo()
        Tenant = self.env['sedana.whatsapp.tenant'].sudo()
        Session = self.env['sedana.whatsapp.session'].sudo()
        Bot = self.env['sedana.whatsapp.bot'].sudo()

        normalized = Session.normalize_phone(phone) if phone else False
        session = Session.get_or_create(normalized, jid=jid, channel=channel)

        body = (text or '').strip()
        body_lower = body.lower()

        Log.log_message(
            phone=normalized or phone,
            direction='inbound',
            body=body,
            wamid=message_id,
            channel=channel,
            session=session,
        )

        if body_lower in GLOBAL_MENU_KEYWORDS:
            session.cancel()
            session.clear_tenant()
            replies = [Bot._msg_text(Bot._global_menu_text())]
            self._log_outbound(session, replies, channel)
            return replies

        tenant_from_msg, remainder = Tenant.parse_prefix(text)
        remainder = (remainder or '').strip()
        remainder_lower = remainder.lower()

        if tenant_from_msg:
            session.set_tenant(tenant_from_msg.code)
            if not remainder or remainder_lower in ('menu', 'aide', 'help'):
                replies = Bot.enter_tenant_session(session, tenant_from_msg)
                self._log_outbound(session, replies, channel)
                return replies
            body = remainder
            body_lower = remainder_lower

        tenant = session.get_tenant()
        hub_idle = session._hub_idle_states()
        in_flow = session.state not in hub_idle

        if not tenant and not in_flow:
            auto = Bot.try_rossignol_entry(session, body, body_lower)
            if auto is not None:
                self._log_outbound(session, auto, channel)
                return auto

        if not tenant and not in_flow:
            replies = [Bot._msg_text(Bot._tenant_required_text())]
            self._log_outbound(session, replies, channel)
            return replies

        if not tenant:
            replies = [Bot._msg_text(Bot._tenant_required_text(in_flow=True))]
            self._log_outbound(session, replies, channel)
            return replies

        replies = self._dispatch(tenant, phone, body, session, channel, jid, message_id)
        self._log_outbound(session, replies, channel)
        return replies

    @api.model
    def _dispatch(self, tenant, phone, body, session, channel, jid, message_id):
        if tenant.backend_url:
            return self._forward_to_backend(
                tenant, phone, body, channel, message_id, session,
            )
        Bot = self.env['sedana.whatsapp.bot'].sudo()
        return Bot.handle_client_incoming(
            phone, body, tenant=tenant, session=session, jid=jid, channel=channel,
        )

    @api.model
    def _forward_to_backend(self, tenant, phone, text, channel, message_id, session):
        Bot = self.env['sedana.whatsapp.bot'].sudo()
        base = (tenant.backend_url or '').rstrip('/')
        url = f'{base}/api/v1/whatsapp/incoming'
        payload = {
            'phone': phone,
            'text': text,
            'jid': session.whatsapp_jid if session else None,
            'channel': channel,
            'tenant_code': tenant.code,
            'message_id': message_id,
            'session_id': session.id if session else None,
        }
        headers = {
            'Content-Type': 'application/json',
            'X-Tenant-Code': tenant.code,
        }
        if tenant.backend_api_key:
            headers['X-API-Key'] = tenant.backend_api_key

        try:
            req = urllib.request.Request(
                url,
                data=json.dumps(payload).encode('utf-8'),
                headers=headers,
                method='POST',
            )
            with urllib.request.urlopen(req, timeout=30) as resp:
                data = json.loads(resp.read().decode('utf-8'))
        except urllib.error.HTTPError as exc:
            _logger.error(
                'Forward %s → %s : HTTP %s', tenant.code, url, exc.code,
            )
            self.env['sedana.whatsapp.message.log'].sudo().log_message(
                phone=phone,
                direction='outbound',
                body=f'Forward failed HTTP {exc.code}',
                tenant_code=tenant.code,
                channel=channel,
                error=str(exc),
                session=session,
            )
            return [Bot._msg_text(
                f"*{tenant.name}* est temporairement indisponible.\n"
                "Réessayez plus tard ou tapez *GLOBAL MENU*."
            )]
        except Exception as exc:
            _logger.exception('Forward %s → %s', tenant.code, url)
            self.env['sedana.whatsapp.message.log'].sudo().log_message(
                phone=phone,
                direction='outbound',
                body='Forward failed',
                tenant_code=tenant.code,
                channel=channel,
                error=str(exc),
                session=session,
            )
            return [Bot._msg_text(
                f"*{tenant.name}* est temporairement indisponible.\n"
                "Réessayez plus tard ou tapez *GLOBAL MENU*."
            )]

        if not data.get('success'):
            err = (data.get('error') or {}).get('message') or data.get('error') or 'Erreur backend'
            return [Bot._msg_text(f"Erreur {tenant.code} : {err}")]

        result = data.get('data') or {}
        messages = result.get('messages') or []
        if result.get('session_state') and session:
            state = result['session_state']
            if state in dict(session._fields['state'].selection):
                session.write({'state': state})
        return messages or [Bot._msg_text(Bot._menu_text(tenant))]

    @api.model
    def _log_outbound(self, session, replies, channel):
        if not replies:
            return
        Log = self.env['sedana.whatsapp.message.log'].sudo()
        tenant_code = session.tenant_code if session else None
        for msg in replies:
            if msg.get('type') == 'text':
                Log.log_message(
                    phone=session.phone if session else None,
                    direction='outbound',
                    body=msg.get('text', ''),
                    tenant_code=tenant_code,
                    message_type='text',
                    channel=channel,
                    session=session,
                )