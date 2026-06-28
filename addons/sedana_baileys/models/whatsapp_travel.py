# -*- coding: utf-8 -*-
import json
import logging
import math
import urllib.parse

from odoo import api, models

from .http_utils import http_request

_logger = logging.getLogger(__name__)

OSRM_BASE = 'https://router.project-osrm.org/route/v1/driving'


class WhatsAppTravel(models.AbstractModel):
    _name = 'sedana.whatsapp.travel'
    _description = 'Calcul durée de trajet WhatsApp (OSRM)'

    @api.model
    def _haversine_km(self, lat1, lng1, lat2, lng2):
        r = 6371.0
        p1, p2 = math.radians(lat1), math.radians(lat2)
        dp = math.radians(lat2 - lat1)
        dl = math.radians(lng2 - lng1)
        a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
        return r * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

    @api.model
    def driving_duration_seconds(self, origin_lat, origin_lng, dest_lat, dest_lng):
        """Durée trajet voiture en secondes - OSRM puis estimation haversine."""
        try:
            o_lat, o_lng = float(origin_lat), float(origin_lng)
            d_lat, d_lng = float(dest_lat), float(dest_lng)
        except (TypeError, ValueError):
            return None

        coords = f'{o_lng},{o_lat};{d_lng},{d_lat}'
        url = f'{OSRM_BASE}/{urllib.parse.quote(coords, safe=";,")}?overview=false'
        try:
            code, body = http_request(url, method='GET', timeout=12)
            if code == 200:
                data = json.loads(body or '{}')
                routes = data.get('routes') or []
                if routes and routes[0].get('duration') is not None:
                    return int(routes[0]['duration'])
        except Exception as exc:
            _logger.warning('OSRM indisponible - fallback haversine : %s', exc)

        km = self._haversine_km(o_lat, o_lng, d_lat, d_lng)
        if km <= 0:
            return None
        avg_kmh = 25.0
        return int((km / avg_kmh) * 3600)

    @api.model
    def format_duration(self, seconds, lang='fr'):
        if not seconds or seconds < 0:
            return ''
        lang = (lang or 'fr')[:2]
        minutes = max(1, int(round(seconds / 60)))
        if minutes < 60:
            if lang == 'en':
                return f'about {minutes} min'
            return f'environ {minutes} min'
        hours = minutes // 60
        rem = minutes % 60
        if lang == 'en':
            if rem:
                return f'about {hours} h {rem} min'
            return f'about {hours} h'
        if rem:
            return f'environ {hours} h {rem} min'
        return f'environ {hours} h'