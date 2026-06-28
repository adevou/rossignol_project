# -*- coding: utf-8 -*-
import hashlib
import logging
import time

from odoo import api, models

_logger = logging.getLogger(__name__)

_DEDUP_CACHE = {}
_DEDUP_WINDOW_SEC = 20


def _dedup_fingerprint(phone, payload):
    phone_key = (phone or '').strip()
    if isinstance(payload, str):
        body = payload.strip()
        if not body:
            return None
        digest = hashlib.sha256(body.encode('utf-8')).hexdigest()[:24]
        return phone_key, f'text:{digest}'
    if isinstance(payload, dict):
        msg_type = payload.get('type', 'text')
        if msg_type == 'location':
            parts = (
                msg_type,
                str(payload.get('latitude') or ''),
                str(payload.get('longitude') or ''),
                (payload.get('name') or '').strip(),
            )
        elif msg_type == 'image':
            parts = (
                msg_type,
                (payload.get('image_url') or '')[:200],
                (payload.get('caption') or '').strip(),
            )
        elif msg_type == 'interactive_media_carousel':
            parts = (
                msg_type,
                (payload.get('body') or '').strip(),
                str(len(payload.get('cards') or [])),
            )
        elif msg_type == 'interactive_location_request':
            parts = (msg_type, (payload.get('body') or '').strip())
        elif msg_type in ('interactive_buttons', 'interactive_cta_url'):
            parts = (
                msg_type,
                (payload.get('body') or '').strip(),
                str(payload.get('buttons') or payload.get('url') or ''),
            )
        else:
            parts = ('text', (payload.get('text') or '').strip())
        if not any(parts[1:]):
            return None
        raw = '|'.join(parts)
        digest = hashlib.sha256(raw.encode('utf-8')).hexdigest()[:24]
        return phone_key, digest
    return None


def _is_duplicate_outbound(phone, payload):
    key = _dedup_fingerprint(phone, payload)
    if not key:
        return False
    now = time.time()
    last = _DEDUP_CACHE.get(key)
    if last and now - last < _DEDUP_WINDOW_SEC:
        _logger.info('WhatsApp outbound ignoré (doublon récent) vers %s', phone)
        return True
    _DEDUP_CACHE[key] = now
    if len(_DEDUP_CACHE) > 500:
        cutoff = now - _DEDUP_WINDOW_SEC
        stale = [k for k, ts in _DEDUP_CACHE.items() if ts < cutoff]
        for k in stale:
            _DEDUP_CACHE.pop(k, None)
    return False


class WhatsAppOutbound(models.AbstractModel):
    _name = 'sedana.whatsapp.outbound'
    _description = 'Envoi WhatsApp unifié (Hub / Cloud / Baileys)'

    @api.model
    def send_text(self, phone, text, jid=None, channel=None):
        if not phone or not text:
            return False
        if _is_duplicate_outbound(phone, text):
            return False

        Baileys = self.env['sedana.baileys.client']
        provider = Baileys.get_whatsapp_provider()

        if provider == 'wa_hub':
            Hub = self.env['sedana.whatsapp.hub.client']
            if Hub.send_text(phone, text):
                _logger.info('WhatsApp Hub - message envoyé vers %s', phone)
                return True
            _logger.error('WhatsApp Hub - échec envoi vers %s', phone)
            return False

        Cloud = self.env['sedana.whatsapp.cloud.client']
        if provider == 'cloud_360':
            if Cloud.send_text(phone, text):
                _logger.info('WhatsApp Cloud - message envoyé vers %s', phone)
                return True
            _logger.error('WhatsApp Cloud - échec envoi vers %s', phone)
            return False

        cloud_cfg = Cloud._config()
        use_cloud = channel == 'cloud' or (
            channel != 'baileys' and cloud_cfg.get('enabled') and cloud_cfg.get('api_key')
        )
        if use_cloud:
            if Cloud.send_text(phone, text):
                _logger.info('WhatsApp Cloud - message envoyé vers %s', phone)
                return True
            if channel == 'cloud':
                return False

        if channel == 'cloud':
            return False

        ok = Baileys.send_text(phone, text, jid=jid)
        if ok:
            _logger.info('WhatsApp Baileys - message envoyé vers %s', phone)
        return ok

    @api.model
    def send_image(self, phone, image_url=None, image_base64=None, caption='',
                   jid=None, channel=None):
        if not phone or not (image_url or image_base64):
            return False
        if image_url and _is_duplicate_outbound(phone, {
            'type': 'image',
            'image_url': image_url,
            'caption': caption or '',
        }):
            return False

        Baileys = self.env['sedana.baileys.client']
        provider = Baileys.get_whatsapp_provider()

        if provider == 'wa_hub':
            Hub = self.env['sedana.whatsapp.hub.client']
            if image_url and Hub.send_image(phone, image_url, caption=caption):
                _logger.info('WhatsApp Hub - image envoyée vers %s', phone)
                return True
            if image_url:
                _logger.error('WhatsApp Hub - échec image vers %s', phone)
                return False
            return False

        Cloud = self.env['sedana.whatsapp.cloud.client']
        if provider == 'cloud_360':
            if image_url and Cloud.send_image(phone, image_url, caption=caption):
                return True
            return False

        cloud_cfg = Cloud._config()
        use_cloud = channel == 'cloud' or (
            channel != 'baileys' and cloud_cfg.get('enabled') and cloud_cfg.get('api_key')
        )
        if use_cloud and image_url:
            if Cloud.send_image(phone, image_url, caption=caption):
                return True
            if channel == 'cloud':
                return False

        if channel == 'cloud':
            return False

        return Baileys.send_image(
            phone,
            image_url=image_url,
            image_base64=image_base64,
            caption=caption,
            jid=jid,
        )

    @api.model
    def _dispatch_message(self, phone, msg, jid=None, channel=None):
        msg_type = msg.get('type', 'text')
        if msg_type == 'image':
            return self.send_image(
                phone,
                image_url=msg.get('image_url'),
                image_base64=msg.get('image_base64'),
                caption=msg.get('caption', ''),
                jid=jid,
                channel=channel,
            )
        if msg_type == 'interactive_buttons':
            Cloud = self.env['sedana.whatsapp.cloud.client']
            Baileys = self.env['sedana.baileys.client']
            if Baileys.get_whatsapp_provider() == 'wa_hub':
                Hub = self.env['sedana.whatsapp.hub.client']
                return Hub.send_messages(phone, [msg])
            if Baileys.get_whatsapp_provider() == 'cloud_360':
                return Cloud.send_interactive_buttons(
                    phone, msg.get('body', ''), msg.get('buttons') or [],
                )
            return False
        if msg_type == 'interactive_cta_url':
            Cloud = self.env['sedana.whatsapp.cloud.client']
            Baileys = self.env['sedana.baileys.client']
            if Baileys.get_whatsapp_provider() == 'wa_hub':
                Hub = self.env['sedana.whatsapp.hub.client']
                return Hub.send_messages(phone, [msg])
            if Baileys.get_whatsapp_provider() == 'cloud_360':
                return Cloud.send_interactive_cta_url(
                    phone,
                    msg.get('body', ''),
                    msg.get('display_text', 'Ouvrir'),
                    msg.get('url', ''),
                )
            return False
        if msg_type == 'location':
            Cloud = self.env['sedana.whatsapp.cloud.client']
            Baileys = self.env['sedana.baileys.client']
            if Baileys.get_whatsapp_provider() == 'wa_hub':
                Hub = self.env['sedana.whatsapp.hub.client']
                return Hub.send_messages(phone, [msg])
            if Baileys.get_whatsapp_provider() == 'cloud_360':
                return Cloud.send_location(
                    phone,
                    msg.get('latitude'),
                    msg.get('longitude'),
                    name=msg.get('name', ''),
                    address=msg.get('address', ''),
                )
            return False
        if msg_type == 'interactive_media_carousel':
            Cloud = self.env['sedana.whatsapp.cloud.client']
            Baileys = self.env['sedana.baileys.client']
            if Baileys.get_whatsapp_provider() == 'wa_hub':
                Hub = self.env['sedana.whatsapp.hub.client']
                return Hub.send_messages(phone, [msg])
            if Baileys.get_whatsapp_provider() == 'cloud_360':
                return Cloud.send_interactive_media_carousel(
                    phone,
                    msg.get('body', ''),
                    msg.get('cards') or [],
                )
            return False
        if msg_type == 'interactive_location_request':
            Cloud = self.env['sedana.whatsapp.cloud.client']
            Baileys = self.env['sedana.baileys.client']
            if Baileys.get_whatsapp_provider() == 'wa_hub':
                Hub = self.env['sedana.whatsapp.hub.client']
                return Hub.send_messages(phone, [msg])
            if Baileys.get_whatsapp_provider() == 'cloud_360':
                return Cloud.send_location_request(phone, msg.get('body', ''))
            return False
        return self.send_text(phone, msg.get('text', ''), jid=jid, channel=channel)

    @api.model
    def send_messages(self, phone, messages, jid=None, channel=None):
        if not messages:
            return False

        Baileys = self.env['sedana.baileys.client']
        if Baileys.get_whatsapp_provider() == 'wa_hub':
            Hub = self.env['sedana.whatsapp.hub.client']
            hub_messages = []
            for msg in messages:
                if _is_duplicate_outbound(phone, msg):
                    continue
                msg_type = msg.get('type', 'text')
                if msg_type == 'image' and msg.get('image_url'):
                    hub_messages.append({
                        'type': 'image',
                        'image_url': msg.get('image_url'),
                        'caption': msg.get('caption', ''),
                    })
                elif msg_type == 'interactive_buttons':
                    hub_messages.append({
                        'type': 'interactive_buttons',
                        'body': msg.get('body', ''),
                        'buttons': msg.get('buttons') or [],
                    })
                elif msg_type == 'interactive_cta_url':
                    hub_messages.append({
                        'type': 'interactive_cta_url',
                        'body': msg.get('body', ''),
                        'display_text': msg.get('display_text', 'Ouvrir'),
                        'url': msg.get('url', ''),
                    })
                elif msg_type == 'location':
                    hub_messages.append({
                        'type': 'location',
                        'latitude': msg.get('latitude'),
                        'longitude': msg.get('longitude'),
                        'name': msg.get('name', ''),
                        'address': msg.get('address', ''),
                    })
                elif msg_type == 'interactive_media_carousel':
                    hub_messages.append({
                        'type': 'interactive_media_carousel',
                        'body': msg.get('body', ''),
                        'cards': msg.get('cards') or [],
                    })
                elif msg_type == 'interactive_location_request':
                    hub_messages.append({
                        'type': 'interactive_location_request',
                        'body': msg.get('body', ''),
                    })
                elif msg.get('text'):
                    hub_messages.append({'type': 'text', 'text': msg.get('text')})
            if hub_messages and Hub.send_messages(phone, hub_messages):
                return True
            return False

        sent_any = False
        for msg in messages:
            if _is_duplicate_outbound(phone, msg):
                continue
            ok = self._dispatch_message(phone, msg, jid=jid, channel=channel)
            sent_any = sent_any or ok
            if len(messages) > 1:
                time.sleep(0.5)
        return sent_any