import secrets
import uuid
from decimal import Decimal

from django.conf import settings
from django.db import models
from django.utils import timezone

from businesses.models import Business


class RestaurantProfile(models.Model):
    STATUS_CHOICES = (
        ('ACTIVE', 'Actif'),
        ('SUSPENDED', 'Suspendu'),
        ('CLOSED', 'Fermé'),
    )
    VENUE_KINDS = (
        ('RESTAURANT', 'Restaurant'),
        ('BAR', 'Bar'),
        ('CAFE', 'Café'),
        ('TRAITEUR', 'Traiteur'),
    )
    PRICE_RANGES = (
        ('', 'Non renseigné'),
        ('1', 'Abordable'),
        ('2', 'Moyen'),
        ('3', 'Élevé'),
    )

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    business = models.OneToOneField(
        Business, on_delete=models.CASCADE, related_name='restaurant_profile',
    )
    trade_name = models.CharField(max_length=255, blank=True, default='')
    venue_kind = models.CharField(max_length=20, choices=VENUE_KINDS, default='RESTAURANT')
    cuisine_type = models.CharField(max_length=120, blank=True, default='')
    seats = models.PositiveSmallIntegerField(null=True, blank=True)
    opening_hours = models.CharField(max_length=255, blank=True, default='')
    # Horaires structurés par jour : {"mon": {"open": "11:00", "close": "23:00"}, ...}
    # Jour absent = fermé ce jour-là. Vide = horaires libres (texte ci-dessus).
    opening_hours_structured = models.JSONField(default=dict, blank=True)
    description = models.TextField(blank=True, default='')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='ACTIVE')
    takeaway = models.BooleanField(default=False)
    delivery = models.BooleanField(default=False)
    reservations_open = models.BooleanField(default=True)
    price_range = models.CharField(max_length=2, choices=PRICE_RANGES, blank=True, default='')
    gallery = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Fiche restauration'
        verbose_name_plural = 'Fiches restauration'

    def __str__(self):
        return self.trade_name or getattr(self.business, 'name', str(self.pk))


class MenuItem(models.Model):
    SECTIONS = (
        ('entrees', 'Entrées'),
        ('plats', 'Plats'),
        ('desserts', 'Desserts'),
        ('boissons', 'Boissons'),
        ('autre', 'Autre'),
    )

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    restaurant = models.ForeignKey(
        Business, on_delete=models.CASCADE, related_name='menu_items',
    )
    name = models.CharField(max_length=160)
    description = models.TextField(blank=True, default='')
    section = models.CharField(max_length=20, choices=SECTIONS, default='plats')
    price = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0'))
    currency = models.CharField(max_length=10, default='BIF')
    image = models.CharField(max_length=500, blank=True, default='')
    tags = models.JSONField(default=list, blank=True)
    is_available = models.BooleanField(default=True)
    sort_order = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['sort_order', 'name']
        indexes = [
            models.Index(fields=['restaurant', 'is_available']),
        ]

    def __str__(self):
        return self.name


class TableBooking(models.Model):
    STATUS_CHOICES = (
        ('PENDING', 'En attente'),
        ('CONFIRMED', 'Confirmée'),
        ('REFUSED', 'Refusée'),
        ('CANCELLED', 'Annulée'),
    )

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    restaurant = models.ForeignKey(
        Business, on_delete=models.CASCADE, related_name='table_bookings',
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='table_bookings',
    )
    guest_name = models.CharField(max_length=160)
    guest_phone = models.CharField(max_length=50, blank=True, default='')
    guest_email = models.EmailField(blank=True, default='')
    party_size = models.PositiveSmallIntegerField(default=2)
    booked_for = models.DateTimeField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='PENDING')
    notes = models.TextField(blank=True, default='')
    manager_note = models.TextField(blank=True, default='')
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-booked_for', '-created_at']
        indexes = [
            models.Index(fields=['restaurant', 'status']),
            models.Index(fields=['restaurant', 'booked_for']),
        ]

    def __str__(self):
        return f'{self.guest_name} · {self.booked_for}'


class RestaurantOrder(models.Model):
    """Commande en ligne (à emporter / livraison) payée via BurundiPay."""

    STATUS_CHOICES = (
        ('PENDING', 'En attente'),
        ('CONFIRMED', 'Confirmée'),
        ('REFUSED', 'Refusée'),
        ('CANCELLED', 'Annulée'),
        ('FULFILLED', 'Terminée'),
    )
    FULFILLMENT_CHOICES = (
        ('TAKEAWAY', 'À emporter'),
        ('DELIVERY', 'Livraison'),
    )
    PAYMENT_STATUS_CHOICES = (
        ('UNPAID', 'Non payé'),
        ('AWAITING_PIN', 'PIN en attente'),
        ('PAID', 'Payé'),
        ('FAILED', 'Échec'),
        ('WAIVED', 'Exonéré'),
    )

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    restaurant = models.ForeignKey(
        Business, on_delete=models.CASCADE, related_name='restaurant_orders',
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='restaurant_orders',
    )
    reference = models.CharField(max_length=40, unique=True, blank=True, default='')
    guest_name = models.CharField(max_length=160)
    guest_phone = models.CharField(max_length=50, blank=True, default='')
    guest_email = models.EmailField(blank=True, default='')
    # Instantané serveur : [{menu_item, name, price, quantity, line_total}]
    items = models.JSONField(default=list, blank=True)
    total_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0'))
    currency = models.CharField(max_length=10, default='BIF')
    fulfillment = models.CharField(
        max_length=20, choices=FULFILLMENT_CHOICES, default='TAKEAWAY',
    )
    delivery_address = models.CharField(max_length=255, blank=True, default='')
    notes = models.TextField(blank=True, default='')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='PENDING')
    payment_status = models.CharField(
        max_length=20, choices=PAYMENT_STATUS_CHOICES, default='UNPAID',
    )
    payment_token = models.CharField(max_length=64, blank=True, default='')
    payer_phone = models.CharField(max_length=20, blank=True, default='')
    payment_provider_reference = models.CharField(max_length=120, blank=True, default='')
    payment_note = models.CharField(max_length=255, blank=True, default='')
    paid_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['restaurant', 'status']),
            models.Index(fields=['restaurant', 'created_at']),
        ]

    def save(self, *args, **kwargs):
        if not self.payment_token:
            self.payment_token = secrets.token_urlsafe(36)[:48]
        super().save(*args, **kwargs)

    def __str__(self):
        return self.reference or f'Commande {self.pk}'


def next_order_reference(restaurant):
    year = timezone.now().year
    pattern = f'CMD-{year}-'
    last = (
        RestaurantOrder.objects.filter(
            restaurant=restaurant, reference__startswith=pattern,
        ).order_by('-reference').values_list('reference', flat=True).first()
    )
    seq = 1
    if last:
        try:
            seq = int(str(last).rsplit('-', 1)[-1]) + 1
        except (TypeError, ValueError):
            seq = 1
    return f'{pattern}{seq:06d}'
