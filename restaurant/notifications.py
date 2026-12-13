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


def _send_mail_to(recipient: str, subject: str, body: str) -> dict:
    recipient = (recipient or '').strip()
    if not recipient:
        return {'ok': False, 'sent': False, 'error': 'Aucune adresse email.', 'recipient': ''}
    from_email = getattr(settings, 'DEFAULT_FROM_EMAIL', '') or 'info.isokohub@gmail.com'
    try:
        send_mail(
            subject=subject, message=body, from_email=from_email,
            recipient_list=[recipient], fail_silently=False,
        )
        return {'ok': True, 'sent': True, 'error': '', 'recipient': recipient}
    except Exception:
        logger.exception('Email commande restaurant échoué')
        return {'ok': False, 'sent': False, 'error': 'Échec envoi email.', 'recipient': recipient}


def _order_lines(order) -> str:
    lines = []
    for item in order.items or []:
        qty = item.get('quantity', 1)
        name = item.get('name', '')
        total = item.get('line_total', '')
        lines.append(f'  - {qty} × {name} : {total} {order.currency}')
    return '\n'.join(lines)


def notify_order_requested(order) -> dict:
    """Email au client (si email) et à l'établissement (nouvelle commande)."""
    restaurant = order.restaurant
    profile = getattr(restaurant, 'restaurant_profile', None) if restaurant else None
    trade = (getattr(profile, 'trade_name', '') or '').strip() if profile else ''
    restaurant_name = trade or getattr(restaurant, 'name', '')
    mode = 'Livraison' if order.fulfillment == 'DELIVERY' else 'À emporter'
    body = (
        f'Bonjour,\n\n'
        f'Nouvelle commande {order.reference} ({mode}) chez {restaurant_name}.\n\n'
        f'Articles :\n{_order_lines(order)}\n'
        f'Total : {order.total_amount} {order.currency}\n'
        f'Client : {order.guest_name} — {order.guest_phone or order.guest_email}\n'
        + (f'Adresse : {order.delivery_address}\n' if order.delivery_address else '')
        + (f'Note : {order.notes}\n' if order.notes else '')
        + f'\nPaiement : {order.get_payment_status_display()}\n'
        f'— Isoko Hub\n'
    )
    subject = f'[Isoko Hub] Nouvelle commande {order.reference} — {restaurant_name}'
    guest_email = (order.guest_email or '').strip()
    if not guest_email and getattr(order, 'user', None):
        guest_email = (order.user.email or '').strip()
    guest_result = _send_mail_to(guest_email, subject, body) if guest_email else {
        'ok': False, 'sent': False, 'error': 'Pas d’email client.', 'recipient': '',
    }
    resto_result = _send_mail_to(
        getattr(restaurant, 'email', ''), subject, body,
    )
    return {'guest': guest_result, 'restaurant': resto_result, 'type': 'ORDER_REQUESTED'}


def notify_order_status(order) -> dict:
    guest_email = (order.guest_email or '').strip()
    if not guest_email and getattr(order, 'user', None):
        guest_email = (order.user.email or '').strip()
    labels = dict(order.STATUS_CHOICES)
    body = (
        f'Bonjour {order.guest_name},\n\n'
        f'Votre commande {order.reference} est {labels.get(order.status, order.status)}.\n'
        f'Total : {order.total_amount} {order.currency} — Paiement : {order.get_payment_status_display()}\n\n'
        f'— Isoko Hub\n'
    )
    result = _send_mail_to(
        guest_email, f'[Isoko Hub] Commande {order.reference} : {labels.get(order.status, order.status)}', body,
    )
    result['type'] = 'ORDER_STATUS'
    return result
