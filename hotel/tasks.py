"""Tâches Celery hôtel.

Expiration des demandes de réservation publiques restées impayées :
une réservation ``PENDING`` non payée bloque une chambre indéfiniment
si rien ne la libère. Passé ``HOTEL_PENDING_EXPIRY_HOURS`` (défaut 24 h),
elle passe en ``EXPIRED`` et la chambre redevient disponible.
(Planifiée en base via django_celery_beat — migration 0014.)
"""
from datetime import timedelta

from celery import shared_task
from django.conf import settings
from django.utils import timezone

from .models import Reservation
from .services import audit


def _expiry_cutoff():
    try:
        hours = int(getattr(settings, 'HOTEL_PENDING_EXPIRY_HOURS', 24) or 24)
    except (TypeError, ValueError):
        hours = 24
    return timezone.now() - timedelta(hours=max(hours, 1))


@shared_task(name='hotel.tasks.expire_unpaid_pending_reservations', ignore_result=True)
def expire_unpaid_pending_reservations():
    """Expire les PENDING impayées (UNPAID/FAILED) trop anciennes.

    Les réservations sans frais sont ``PAID`` dès la création et les
    paiements en cours de validation PIN (``AWAITING_PIN``) ne sont
    pas expirés ici.
    """
    cutoff = _expiry_cutoff()
    expired = 0
    qs = Reservation.objects.filter(
        status='PENDING',
        payment_status__in=('UNPAID', 'FAILED'),
        created_at__lt=cutoff,
    ).select_related('hotel')
    for res in qs.iterator():
        res.status = 'EXPIRED'
        note = 'Expirée automatiquement : paiement non reçu dans le délai.'
        res.payment_note = f'{res.payment_note} {note}'.strip()[:255]
        res.save(update_fields=['status', 'payment_note', 'updated_at'])
        audit(res.hotel, None, 'PENDING_EXPIRED', 'Reservation', res.id)
        expired += 1
    return expired
