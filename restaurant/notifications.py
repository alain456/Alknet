"""Emails client — réservations restaurant (demande, confirmation, refus)."""
from __future__ import annotations

import logging

from django.conf import settings
from django.core.mail import send_mail

logger = logging.getLogger(__name__)


def guest_contact_email(booking) -> str:
    user = getattr(booking, 'user', None)
    if user and getattr(user, 'email', None):
        return (user.email or '').strip()
    return getattr(booking, 'guest_email', '').strip() or ''


def guest_display_name(booking) -> str:
    name = (getattr(booking, 'guest_name', '') or '').strip()
    if name:
        return name
    user = getattr(booking, 'user', None)
    if user:
        name = ' '.join(filter(None, [getattr(user, 'first_name', ''), getattr(user, 'last_name', '')]))
    return name or 'Client'


def _restaurant_profile(booking):
    restaurant = getattr(booking, 'restaurant', None)
    return getattr(restaurant, 'restaurant_profile', None) if restaurant else None


def restaurant_display_name(booking) -> str:
    restaurant = getattr(booking, 'restaurant', None)
    profile = _restaurant_profile(booking)
    trade = (getattr(profile, 'trade_name', None) or '').strip() if profile else ''
    return trade or getattr(restaurant, 'name', '')


def template_context(booking, reason: str = '') -> dict:
    return {
        'guest_name': guest_display_name(booking),
        'restaurant_name': restaurant_display_name(booking),
        'reference': getattr(booking, 'reference', '') or '',
        'date': str(getattr(booking, 'booked_for', '') or '')[:10],
        'party_size': getattr(booking, 'party_size', 2),
        'reason': reason,
    }


class _SafeDict(dict):
    def __missing__(self, key):
        return '{' + key + '}'


def render_template(template: str, ctx: dict, fallback: str) -> str:
    text = (template or '').strip() or fallback
    try:
        return text.format_map(_SafeDict(ctx))
    except Exception:
        return fallback.format_map(_SafeDict(ctx))


def _send(booking, subject: str, body: str) -> dict:
    recipient = guest_contact_email(booking)
    if not recipient:
        return {
            'ok': False,
            'sent': False,
            'error': 'Aucune adresse email client disponible.',
            'recipient': '',
        }
    from_email = getattr(settings, 'DEFAULT_FROM_EMAIL', '') or 'info.isokohub@gmail.com'
    try:
        send_mail(
            subject=subject,
            message=body,
            from_email=from_email,
            recipient_list=[recipient],
            fail_silently=False,
        )
        return {'ok': True, 'sent': True, 'error': '', 'recipient': recipient}
    except Exception as exc:
        logger.exception('Email réservation %s échoué', getattr(booking, 'reference', ''))
        return {'ok': False, 'sent': False, 'error': str(exc), 'recipient': recipient}


DEFAULT_REQUEST = (
    'Bonjour {guest_name},\n\n'
    'Nous avons bien reçu votre demande de réservation chez {restaurant_name}.\n\n'
    'Référence : {reference}\n'
    'Date : {date}\n'
    'Invités : {party_size}\n\n'
    'L\'établissement confirmera ou refusera votre demande après validation.\n'
    'Vous recevrez un nouvel email dès qu\'une décision sera prise.\n\n'
    '— {restaurant_name} via Isoko Hub\n'
)

DEFAULT_CONFIRM = (
    'Bonjour {guest_name},\n\n'
    'Bonne nouvelle : votre réservation chez {restaurant_name} est confirmée.\n\n'
    'Référence : {reference}\n'
    'Date : {date}\n'
    'Invités : {party_size}\n\n'
    'Nous vous attendons !\n\n'
    '— {restaurant_name} via Isoko Hub\n'
)

DEFAULT_REJECT = (
    'Bonjour {guest_name},\n\n'
    'Votre demande de réservation chez {restaurant_name} n\'a pas pu être acceptée.\n\n'
    'Référence : {reference}\n'
    'Date : {date}\n'
    'Invités : {party_size}\n\n'
    'Motif : {reason}\n\n'
    'Vous pouvez effectuer une nouvelle demande ou contacter l\'établissement.\n\n'
    '— {restaurant_name} via Isoko Hub\n'
)


def notify_reservation_requested(booking) -> dict:
    ctx = template_context(booking)
    profile = _restaurant_profile(booking)
    template = getattr(profile, 'reservation_request_email_message', '') if profile else ''
    body = render_template(template, ctx, DEFAULT_REQUEST)
    result = _send(booking, subject=f'[Isoko Hub] Demande de réservation {getattr(booking, "reference", "")} reçue', body=body)
    result['type'] = 'RESERVATION_REQUESTED'
    return result


def notify_reservation_confirmed(booking) -> dict:
    ctx = template_context(booking)
    profile = _restaurant_profile(booking)
    template = getattr(profile, 'reservation_confirm_email_message', '') if profile else ''
    body = render_template(template, ctx, DEFAULT_CONFIRM)
    result = _send(booking, subject=f'[Isoko Hub] Réservation {getattr(booking, "reference", "")} confirmée', body=body)
    result['type'] = 'RESERVATION_CONFIRMED'
    return result


def notify_reservation_rejected(booking, reason: str = '') -> dict:
    ctx = template_context(booking, reason=reason)
    profile = _restaurant_profile(booking)
    template = getattr(profile, 'reservation_reject_email_message', '') if profile else ''
    body = render_template(template, ctx, DEFAULT_REJECT)
    result = _send(booking, subject=f'[Isoko Hub] Réservation {getattr(booking, "reference", "")} refusée', body=body)
    result['type'] = 'RESERVATION_REJECTED'
    return result
