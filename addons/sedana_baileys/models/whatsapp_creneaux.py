# -*- coding: utf-8 -*-
import json
import math
from datetime import datetime, timedelta, date, time

from odoo.addons.rossignol_booking.models.creneaux_hold import CreneauxHold


DUREES_HEURES = [1, 2, 3, 4]


class WhatsAppCreneauxHelper:
    """Calcul des créneaux disponibles (aligné sur frontend/src/lib/creneaux.ts)."""

    @classmethod
    def odoo_day_of_week(cls, d):
        return (d.weekday()) % 7

    @classmethod
    def float_to_time(cls, value):
        hours = int(value)
        minutes = int(round((value - hours) * 60))
        return f'{hours:02d}:{minutes:02d}'

    @classmethod
    def time_to_float(cls, time_str):
        parts = time_str.split(':')
        return int(parts[0]) + int(parts[1]) / 60

    @classmethod
    def build_hour_slots(cls, horaires, d):
        plage = horaires.get(cls.odoo_day_of_week(d))
        if not plage:
            return []
        slots = []
        heure_ouverture = plage['heure_ouverture']
        heure_fermeture = plage['heure_fermeture']
        start = int(math.ceil(heure_ouverture))
        end = int(heure_fermeture)
        for h in range(start, end):
            if h >= heure_ouverture and h + 1 <= heure_fermeture:
                slots.append(cls.float_to_time(h))
        return slots

    @classmethod
    def _parse_dt(cls, value):
        if isinstance(value, datetime):
            return value.replace(tzinfo=None) if value.tzinfo else value
        return datetime.fromisoformat(str(value).replace('Z', '+00:00')).replace(tzinfo=None)

    @classmethod
    def overlaps(cls, start_a, end_a, start_b, end_b):
        return start_a < end_b and end_a > start_b

    @classmethod
    def get_creneaux_for_date(cls, occupes, d):
        day_start = datetime.combine(d, time.min)
        day_end = datetime.combine(d, time.max)
        result = []
        for occ in occupes:
            start = cls._parse_dt(occ['date_debut'])
            end = cls._parse_dt(occ['date_fin'])
            if start < day_end and end > day_start:
                result.append({'start': start, 'end': end})
        return result

    @classmethod
    def time_str_to_datetime(cls, d, time_str):
        hours, minutes = map(int, time_str.split(':'))
        return datetime.combine(d, time(hours, minutes))

    @classmethod
    def is_slot_free(cls, d, heure_debut, duree_heures, occupes, horaires=None):
        start = cls.time_str_to_datetime(d, heure_debut)
        end = start + timedelta(hours=duree_heures)

        if horaires:
            plage = horaires.get(cls.odoo_day_of_week(d))
            if not plage:
                return False
            start_minutes = start.hour * 60 + start.minute
            end_minutes = end.hour * 60 + end.minute
            open_minutes = plage['heure_ouverture'] * 60
            close_minutes = plage['heure_fermeture'] * 60
            if start_minutes < open_minutes or end_minutes > close_minutes:
                return False

        day_occupes = cls.get_creneaux_for_date(occupes, d)
        return not any(
            cls.overlaps(start, end, o['start'], o['end'])
            for o in day_occupes
        )

    @classmethod
    def date_has_available_slots(cls, d, occupes, horaires, durees=None):
        durees = durees or DUREES_HEURES
        hours = cls.build_hour_slots(horaires, d)
        if not hours:
            return False
        return any(
            cls.is_slot_free(d, hour, int(dur), occupes, horaires)
            for hour in hours
            for dur in durees
        )

    @classmethod
    def get_available_dates(cls, horaires, occupes, days=14, start=None, durees=None):
        durees = durees or DUREES_HEURES
        start = start or date.today() + timedelta(days=1)
        available = []
        current = start
        for _ in range(days):
            if cls.date_has_available_slots(current, occupes, horaires, durees):
                available.append(current)
            current += timedelta(days=1)
        return available

    @classmethod
    def get_available_hours(cls, d, horaires, occupes, durees=None):
        durees = durees or DUREES_HEURES
        all_hours = cls.build_hour_slots(horaires, d)
        return [
            hour for hour in all_hours
            if any(cls.is_slot_free(d, hour, int(dur), occupes, horaires) for dur in durees)
        ]

    @classmethod
    def get_available_durations(cls, d, heure_debut, horaires, occupes, durees=None):
        durees = durees or DUREES_HEURES
        return [
            dur for dur in durees
            if cls.is_slot_free(d, heure_debut, int(dur), occupes, horaires)
        ]

    @classmethod
    def fetch_creneaux_data(cls, env, salle_id, date_debut, date_fin, exclude_session_id=None):
        """Charge horaires + créneaux occupés (réservations, fermetures, holds)."""
        Salle = env['rossignol.salle'].sudo()
        salle = Salle.browse(salle_id)
        if not salle.exists() or not salle.active:
            return None

        period_start = datetime.combine(date_debut, time.min)
        period_end = datetime.combine(date_fin, time.max)

        Reservation = env['rossignol.reservation'].sudo()
        reservations = Reservation.search([
            ('salle_id', '=', salle_id),
            ('state', 'not in', ['cancelled']),
            ('date_debut', '<', period_end),
            ('date_fin', '>', period_start),
        ])

        Fermeture = env['rossignol.fermeture'].sudo()
        fermetures = Fermeture.search([
            '|',
            ('salle_id', '=', salle_id),
            ('salle_id', '=', False),
            ('date_debut', '<=', period_end),
            ('date_fin', '>=', period_start),
            ('active', '=', True),
        ])

        creneaux_occupes = []
        for res in reservations:
            creneaux_occupes.append({
                'date_debut': res.date_debut.isoformat(),
                'date_fin': res.date_fin.isoformat(),
                'type': 'reservation',
                'reservation_id': res.id,
                'reference': res.reference,
            })
        for fermeture in fermetures:
            creneaux_occupes.append({
                'date_debut': fermeture.date_debut.isoformat(),
                'date_fin': fermeture.date_fin.isoformat(),
                'type': 'fermeture',
            })

        creneaux_occupes.extend(
            CreneauxHold.holds_as_creneaux(salle_id, exclude_session_id=exclude_session_id)
        )

        horaires = {
            int(d.jour_semaine): {
                'heure_ouverture': d.heure_ouverture,
                'heure_fermeture': d.heure_fermeture,
            }
            for d in salle.disponibilite_ids.filtered(lambda x: x.active)
        }

        derniere_maj = None
        for record in list(reservations) + list(fermetures):
            if record.write_date and (derniere_maj is None or record.write_date > derniere_maj):
                derniere_maj = record.write_date

        return {
            'horaires': horaires,
            'creneaux_occupes': creneaux_occupes,
            'derniere_maj': derniere_maj.isoformat() if derniere_maj else None,
            'salle': salle,
        }

    @classmethod
    def is_reservation_slot_still_available(cls, env, reservation):
        """Vérifie si le créneau d'une réservation pending est encore libre."""
        if reservation.state == 'cancelled':
            return False, 'Cette réservation est annulée.'
        if reservation.state in ('confirmed', 'done'):
            return True, None

        Reservation = env['rossignol.reservation'].sudo()
        conflits = Reservation.search([
            ('id', '!=', reservation.id),
            ('salle_id', '=', reservation.salle_id.id),
            ('state', 'not in', ['cancelled']),
            ('date_debut', '<', reservation.date_fin),
            ('date_fin', '>', reservation.date_debut),
        ])
        if conflits:
            return False, (
                f"Le créneau n'est plus disponible (conflit *{conflits[0].reference}*)."
            )

        start = reservation.date_debut.date()
        data = cls.fetch_creneaux_data(env, reservation.salle_id.id, start, start)
        if not data:
            return False, 'Impossible de vérifier les disponibilités.'

        heure = reservation.date_debut.strftime('%H:%M')
        duree = max(1, int(round(reservation.duree or 1)))
        occupes = [
            o for o in data['creneaux_occupes']
            if o.get('reservation_id') != reservation.id
        ]
        if not cls.is_slot_free(start, heure, duree, occupes, data['horaires']):
            return False, "Le créneau n'est plus disponible pour cette salle."
        return True, None

    @classmethod
    def snapshot_json(cls, data):
        return json.dumps({
            'derniere_maj': data.get('derniere_maj'),
            'creneaux_count': len(data.get('creneaux_occupes', [])),
        }, ensure_ascii=False)