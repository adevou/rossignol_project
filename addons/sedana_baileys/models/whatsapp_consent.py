# -*- coding: utf-8 -*-
import logging

from odoo import api, models

from .wa_i18n import normalize_lang, t

_logger = logging.getLogger(__name__)

OPT_OUT_KEYWORDS = frozenset({
    'stop', 'arret', 'arrêt', 'unsubscribe', 'desabonner', 'désabonner',
    'desinscrire', 'désinscrire', 'optout', 'opt-out', 'stopall',
})


class WhatsAppConsentGate(models.AbstractModel):
    _name = 'sedana.whatsapp.consent.gate'
    _description = 'Garde consentement CGU (API hub SEDANA PLUS)'

    @api.model
    def policy_enforced(self):
        cfg = self.env['sedana.baileys.client']._config()
        if not cfg.get('enforce_consent', True):
            return False
        provider = cfg.get('whatsapp_provider') or 'baileys'
        return provider in ('wa_hub', 'cloud_360')

    @api.model
    def _hub_configured(self):
        cfg = self.env['sedana.baileys.client']._config()
        client = self.env['sedana.whatsapp.client'].sudo().get_local()
        return bool(
            (cfg.get('hub_api_url') or '').strip()
            and client
            and client.get_hub_outbound_api_key()
        )

    @api.model
    def fetch_status(self, phone, channel='cloud'):
        Hub = self.env['sedana.whatsapp.hub.client'].sudo()
        return Hub.fetch_consent_status(phone, channel=channel)

    @api.model
    def _consent_messages(self, status, lang):
        Bot = self.env['sedana.whatsapp.bot'].sudo()
        lang = normalize_lang(lang)
        state = (status or {}).get('state') or 'pending'
        url = (status or {}).get('consent_url') or ''
        masked = (status or {}).get('masked_phone') or ''

        if state == 'suspended':
            body = t('consent_suspended_body', lang)
        else:
            body = t('consent_required_body', lang, phone=masked or '-')

        if url:
            return [Bot._msg_interactive_cta_url(
                body, t('consent_cta', lang), url,
            )]
        return [Bot._msg_text(body)]

    @api.model
    def handle_inbound(self, phone, text, session=None, channel='cloud', *,
                       hub_consent_accepted=None, lang=None):
        """
        Vérifie le consentement CGU avant traitement bot.
        Retourne une liste de messages si bloqué, None si OK.
        """
        if not self.policy_enforced():
            return None

        if hub_consent_accepted is True:
            return None

        body = (text or '').strip()
        body_lower = body.lower()
        lang = normalize_lang(
            lang or (session.effective_lang() if session else None)
        )

        if body_lower in OPT_OUT_KEYWORDS:
            if self._hub_configured():
                self.env['sedana.whatsapp.hub.client'].sudo().consent_opt_out(phone)
            return {
                'blocked': True,
                'messages': [self.env['sedana.whatsapp.bot'].sudo()._msg_text(
                    t('consent_optout_confirm', lang),
                )],
            }

        if not self._hub_configured():
            _logger.warning('Consentement requis mais hub non configuré - %s', phone)
            return {
                'blocked': True,
                'messages': [self.env['sedana.whatsapp.bot'].sudo()._msg_text(
                    t('consent_hub_unavailable', lang),
                )],
            }

        status = self.fetch_status(phone, channel=channel)
        if status.get('error_code'):
            _logger.warning(
                'Consentement - hub indisponible (%s) pour %s',
                status.get('error_code'), phone,
            )
            return {
                'blocked': True,
                'messages': [self.env['sedana.whatsapp.bot'].sudo()._msg_text(
                    t('consent_hub_unavailable', lang),
                )],
            }

        if not status.get('enforce'):
            return None

        if status.get('accepted'):
            return None

        return {
            'blocked': True,
            'messages': self._consent_messages(status, lang),
        }

    @api.model
    def unwrap_result(self, result):
        """Normalise la sortie garde consentement."""
        if result is None:
            return None
        if isinstance(result, dict) and result.get('blocked'):
            return result.get('messages') or []
        if isinstance(result, list):
            return result
        return None

    @api.model
    def is_blocked_response(self, result):
        return isinstance(result, dict) and bool(result.get('blocked'))