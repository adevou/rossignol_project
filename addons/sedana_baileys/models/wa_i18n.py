# -*- coding: utf-8 -*-
"""Traductions parcours WhatsApp client (FR / EN)."""

SUPPORTED = frozenset({'fr', 'en'})
DEFAULT = 'fr'

MSGS = {
    'tenant_intro': {
        'fr': (
            '*Bienvenue chez {name} !*\n\n'
            'Souhaitez-vous démarrer une session WhatsApp ?\n'
            'Une fois confirmé, toutes vos commandes seront pour *{name}* - '
            'sans préfixe *{code}*.\n\n'
            '*1* -- Oui, démarrer\n'
            '*2* -- Non, retour au portail (*PLUS*)'
        ),
        'en': (
            '*Welcome to {name}!*\n\n'
            'Would you like to start a WhatsApp session?\n'
            'Once confirmed, all your commands will be for *{name}* - '
            'without the *{code}* prefix.\n\n'
            '*1* -- Yes, start\n'
            '*2* -- No, back to portal (*PLUS*)'
        ),
    },
    'tenant_intro_retry': {
        'fr': 'Répondez *1* pour démarrer ou *2* pour annuler.',
        'en': 'Reply *1* to start or *2* to cancel.',
    },
    'tenant_menu': {
        'fr': (
            '*{title}* - Que souhaitez-vous faire ?\n\n'
            '*1* -- Réserver une salle\n'
            '*2* -- Voir les salles\n'
            '*3* -- Suivre ma réservation (lien paiement si en attente)\n'
            '*4* -- Venir à Rossignol (localisation)\n'
            '*5* -- Payer une réservation (*PAYER* ou référence)\n'
            '*0* -- Retour portail SEDANA PLUS (*PLUS*)\n\n'
            'Site web : {booking_url}'
        ),
        'en': (
            '*{title}* - What would you like to do?\n\n'
            '*1* -- Book a room\n'
            '*2* -- View rooms\n'
            '*3* -- Track my booking (payment link if pending)\n'
            '*4* -- Visit Rossignol (location)\n'
            '*5* -- Pay a booking (*PAY* or reference)\n'
            '*0* -- Back to SEDANA PLUS portal (*PLUS*)\n\n'
            'Website: {booking_url}'
        ),
    },
    'hub_global_menu': {
        'fr': (
            '✨ *SEDANA PLUS*\n\n'
            'Vous quittez *{name}*.\n\n'
            'Tapez *PLUS* sur WhatsApp pour voir tous les établissements '
            'et leurs commandes d\'accès.'
        ),
        'en': (
            '✨ *SEDANA PLUS*\n\n'
            'You are leaving *{name}*.\n\n'
            'Type *PLUS* on WhatsApp to see all venues and how to access them.'
        ),
    },
    'cancel_ok': {
        'fr': 'Réservation annulée.\n\n',
        'en': 'Booking cancelled.\n\n',
    },
    'unknown': {
        'fr': "Je n'ai pas compris.\n\n",
        'en': "I didn't understand.\n\n",
    },
    'unknown_no_tenant': {
        'fr': "Je n'ai pas compris.\nTapez le *code* établissement, ou *PLUS* pour le portail.",
        'en': "I didn't understand.\nType the venue *code*, or *PLUS* for the portal.",
    },
    'tenant_required': {
        'fr': (
            '*{name}*\n\n'
            'Tapez le *code* établissement ou *PLUS* pour le portail.\n'
            'Tapez *1* pour réserver après le menu.'
        ),
        'en': (
            '*{name}*\n\n'
            'Type the venue *code* or *PLUS* for the portal.\n'
            'Type *1* to book after the menu.'
        ),
    },
    'tenant_required_flow': {
        'fr': (
            'Votre session en cours a perdu l\'identifiant. '
            'Relancez avec le préfixe (ex. *ROSSIGNOL RESERVER*).'
        ),
        'en': (
            'Your current session lost its identifier. '
            'Restart with the prefix (e.g. *ROSSIGNOL BOOK*).'
        ),
    },
    'session_status_header': {
        'fr': '*{name}* - session en cours',
        'en': '*{name}* - session in progress',
    },
    'session_cancel_hint': {
        'fr': 'Tapez *ANNULER* pour arrêter.',
        'en': 'Type *CANCEL* to stop.',
    },
    'session_menu_hint': {
        'fr': 'Tapez *MENU* pour le menu principal.',
        'en': 'Type *MENU* for the main menu.',
    },
    'state_labels': {
        'fr': {
            'awaiting_otp': 'Vérification en cours - ouvrez le lien OTP ou répondez *CODE …*',
            'choose_salle': 'Choix de la salle - tapez le numéro de la salle',
            'choose_date': 'Choix de la date - format *JJ/MM/AAAA*',
            'choose_time': 'Choix de l\'heure - tapez l\'heure proposée',
            'choose_duration': 'Choix de la durée - tapez le nombre d\'heures',
            'choose_persons': 'Nombre de personnes - tapez un chiffre',
            'choose_name': 'Votre prénom - tapez votre prénom',
            'recap': 'Récapitulatif - répondez *1* -- OUI ou *2* -- ANNULER',
            'awaiting_payment': 'En attente de paiement',
            'payment_pending': 'Paiement en cours - lien Mobile Money envoyé',
            'follow_reservation': 'Suivi de réservation en cours',
        },
        'en': {
            'awaiting_otp': 'Verification in progress - open the OTP link or reply *CODE …*',
            'choose_salle': 'Choose a room - type the room number',
            'choose_date': 'Choose a date - format *DD/MM/YYYY*',
            'choose_time': 'Choose a time - type the suggested time',
            'choose_duration': 'Choose duration - type number of hours',
            'choose_persons': 'Number of guests - type a number',
            'choose_name': 'Your first name - type your first name',
            'recap': 'Summary - reply *1* -- YES or *2* -- CANCEL',
            'awaiting_payment': 'Awaiting payment',
            'payment_pending': 'Payment in progress - Mobile Money link sent',
            'follow_reservation': 'Booking follow-up in progress',
        },
    },
    'ref_label': {'fr': 'Référence : *{ref}*', 'en': 'Reference: *{ref}*'},
    'room_label': {'fr': 'Salle : {name}', 'en': 'Room: {name}'},
    'slot_lost': {
        'fr': (
            "Le créneau sélectionné n'est plus disponible (prise en temps réel).\n"
            'Choisissez une nouvelle date :'
        ),
        'en': (
            'The selected slot is no longer available (real-time booking).\n'
            'Choose a new date:'
        ),
    },
    'venue_location_request_body': {
        'fr': (
            '*{name}*\n\n'
            '📍 Partagez votre position pour calculer le *temps de trajet* '
            'jusqu\'à Rossignol.\n\n'
            'Appuyez sur le bouton ci-dessous pour envoyer votre localisation '
            '(adresse ou position actuelle).\n\n'
            '_Tapez ANNULER pour revenir au menu._'
        ),
        'en': (
            '*{name}*\n\n'
            '📍 Share your location so we can estimate *travel time* '
            'to Rossignol.\n\n'
            'Tap the button below to send your location '
            '(address or current position).\n\n'
            '_Type CANCEL to return to the menu._'
        ),
    },
    'venue_location_pending': {
        'fr': (
            'En attente de votre position.\n\n'
            'Appuyez sur *Envoyer la localisation* dans le message précédent, '
            'ou tapez *ANNULER*.'
        ),
        'en': (
            'Waiting for your location.\n\n'
            'Tap *Send location* on the previous message, '
            'or type *CANCEL*.'
        ),
    },
    'venue_location_cancelled': {
        'fr': 'Demande de trajet annulée.\n\n',
        'en': 'Route request cancelled.\n\n',
    },
    'venue_location_unavailable': {
        'fr': 'Localisation indisponible pour le moment.\nContact : *+228 70 80 07 07*',
        'en': 'Location unavailable at the moment.\nContact: *+228 70 80 07 07*',
    },
    'venue_location_pin_intro': {
        'fr': '*{name}*\n\n📍 {address}\n\nTouchez la carte ci-dessous pour l\'itinéraire.',
        'en': '*{name}*\n\n📍 {address}\n\nTap the map below for directions.',
    },
    'venue_travel_summary': {
        'fr': (
            '🚗 *Temps de trajet estimé* : {duration}\n'
            '📍 Destination : *{destination}*'
            '{address_line}'
            '{origin_line}'
        ),
        'en': (
            '🚗 *Estimated travel time*: {duration}\n'
            '📍 Destination: *{destination}*'
            '{address_line}'
            '{origin_line}'
        ),
    },
    'venue_travel_no_duration': {
        'fr': '📍 *{destination}*\n📫 {address}',
        'en': '📍 *{destination}*\n📫 {address}',
    },
    'venue_maps_section_body': {
        'fr': (
            '🗺️ *Itinéraire Google Maps*\n'
            'Ouvrez la navigation pas à pas jusqu\'à Rossignol.'
        ),
        'en': (
            '🗺️ *Google Maps directions*\n'
            'Open turn-by-turn navigation to Rossignol.'
        ),
    },
    'venue_maps_cta_body': {
        'fr': 'Itinéraire pas à pas sur Google Maps :',
        'en': 'Turn-by-turn directions on Google Maps:',
    },
    'venue_maps_cta_label': {
        'fr': 'Ouvrir Maps',
        'en': 'Open Maps',
    },
    'venue_vtc_section_body': {
        'fr': (
            '🚕 *Commander un VTC*\n'
            'Service *WWVTC* via SEDANA PLUS - mise en contact rapide '
            'avec un chauffeur pour venir à Rossignol.'
        ),
        'en': (
            '🚕 *Book a ride*\n'
            '*WWVTC* via SEDANA PLUS - quick contact with a driver '
            'to get to Rossignol.'
        ),
    },
    'venue_vtc_cta_label': {
        'fr': 'Commander VTC',
        'en': 'Book VTC',
    },
    'consent_required_body': {
        'fr': (
            '📋 *Bienvenue sur SEDANA PLUS*\n\n'
            'Avant de continuer, vous devez accepter nos *conditions générales* '
            '(données personnelles, loi n°2019-014, *IPDCP*) et consentir aux '
            'messages via *WhatsApp*, *SMS* et canaux de messagerie.\n\n'
            'Numéro : *{phone}*'
        ),
        'en': (
            '📋 *Welcome to SEDANA PLUS*\n\n'
            'Before continuing, you must accept our *terms* (personal data, '
            'Law 2019-014, *IPDCP*) and consent to *WhatsApp*, *SMS* and '
            'messaging channels.\n\n'
            'Number: *{phone}*'
        ),
    },
    'consent_cta': {'fr': 'Lire et accepter', 'en': 'Read and accept'},
    'consent_suspended_body': {
        'fr': (
            '🛑 *Numéro suspendu*\n\n'
            'Vous ne recevrez plus de messages de SEDANA PLUS sur ce numéro.\n\n'
            'Pour vous réabonner, acceptez à nouveau les conditions via le lien ci-dessous.'
        ),
        'en': (
            '🛑 *Number suspended*\n\n'
            'You will no longer receive SEDANA PLUS messages on this number.\n\n'
            'To subscribe again, accept the terms via the link below.'
        ),
    },
    'consent_optout_confirm': {
        'fr': (
            '✅ *Désabonnement enregistré*\n\n'
            'Vous ne recevrez plus de messages SEDANA PLUS sur ce numéro.\n'
            'Pour réactiver le service, acceptez à nouveau nos conditions.'
        ),
        'en': (
            '✅ *Unsubscribed*\n\n'
            'You will no longer receive SEDANA PLUS messages on this number.\n'
            'To reactivate, please accept our terms again.'
        ),
    },
    'consent_hub_unavailable': {
        'fr': (
            'Service temporairement indisponible.\n'
            'Réessayez dans quelques instants ou contactez *+228 70 80 07 07*.'
        ),
        'en': (
            'Service temporarily unavailable.\n'
            'Please try again shortly or contact *+228 70 80 07 07*.'
        ),
    },
    'venue_vtc_prefill': {
        'fr': (
            'Bonjour WWVTC 👋\n'
            'Je souhaite un VTC pour aller à *{destination}*.\n'
            '📫 {address}'
            '{origin_line}'
        ),
        'en': (
            'Hello WWVTC 👋\n'
            'I need a ride to *{destination}*.\n'
            '📫 {address}'
            '{origin_line}'
        ),
    },
}


def normalize_lang(lang):
    code = (lang or '').strip().lower()[:2]
    return code if code in SUPPORTED else DEFAULT


def t(key, lang, **kwargs):
    lang = normalize_lang(lang)
    if key == 'state_labels':
        state = kwargs.get('state', '')
        labels = MSGS.get('state_labels', {})
        return labels.get(lang, {}).get(state) or labels.get(DEFAULT, {}).get(state, state)
    entry = MSGS.get(key, {})
    if isinstance(entry, dict):
        value = entry.get(lang) or entry.get(DEFAULT) or key
    else:
        value = key
    if kwargs:
        return value.format(**kwargs)
    return value