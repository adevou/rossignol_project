# -*- coding: utf-8 -*-
"""Messages d'erreur publics - sans détails techniques ni fournisseurs."""


def otp_send_error(exc):
    msg = str(exc)
    known = {
        'Impossible d\'envoyer le code. Essayez l\'autre canal ou réessayez plus tard.':
            'Impossible d\'envoyer le code. Réessayez ou choisissez un autre moyen de réception.',
        'Moyen de réception non disponible.':
            'Ce moyen de réception n\'est pas disponible pour le moment.',
    }
    return known.get(msg, 'Impossible d\'envoyer le code. Réessayez plus tard.')


def otp_verify_error(exc):
    msg = str(exc)
    known = {
        'Aucun code en attente pour ce numéro':
            'Aucun code en attente. Demandez un nouveau code.',
        'Code expiré - demandez un nouveau code':
            'Code expiré. Demandez un nouveau code.',
        'Trop de tentatives - demandez un nouveau code':
            'Trop de tentatives. Demandez un nouveau code.',
        'Code incorrect':
            'Code incorrect.',
    }
    return known.get(msg, 'Code invalide ou expiré.')


def payment_error(exc):
    msg = str(exc)
    known = {
        'Ce paiement n\'est plus en attente':
            'Ce paiement a déjà été traité.',
        'Ce lien de paiement a expiré':
            'Ce lien de paiement a expiré.',
    }
    return known.get(msg, 'Paiement impossible. Réessayez ou contactez-nous.')