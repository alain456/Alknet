from datetime import datetime

from django.utils import timezone
from rest_framework import serializers

from .models import MenuItem, RestaurantOrder, RestaurantProfile, TableBooking


class RestaurantProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = RestaurantProfile
        fields = (
            'id', 'trade_name', 'venue_kind', 'cuisine_type', 'seats',
            'opening_hours', 'opening_hours_structured', 'description', 'status', 'takeaway', 'delivery',
            'reservations_open', 'price_range', 'gallery',
        )


class MenuItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = MenuItem
        fields = (
            'id', 'name', 'description', 'section', 'price', 'currency',
            'image', 'tags', 'is_available', 'sort_order',
        )


class TableBookingSerializer(serializers.ModelSerializer):
    class Meta:
        model = TableBooking
        fields = (
            'id', 'guest_name', 'guest_phone', 'guest_email', 'party_size',
            'booked_for', 'status', 'notes', 'manager_note', 'created_at',
        )
        read_only_fields = ('status', 'manager_note', 'created_at')


class TableBookingWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = TableBooking
        fields = (
            'guest_name', 'guest_phone', 'guest_email', 'party_size',
            'booked_for', 'notes',
        )

    def validate(self, attrs):
        # Sans email ni téléphone, l'établissement ne peut pas confirmer.
        if not (attrs.get('guest_email') or '').strip() and not (attrs.get('guest_phone') or '').strip():
            raise serializers.ValidationError(
                {'guest_email': 'Indiquez un email ou un téléphone pour recevoir la confirmation.'},
            )
        return attrs


class RestaurantOrderSerializer(serializers.ModelSerializer):
    class Meta:
        model = RestaurantOrder
        fields = (
            'id', 'reference', 'guest_name', 'guest_phone', 'guest_email',
            'items', 'total_amount', 'currency', 'fulfillment', 'delivery_address',
            'notes', 'status', 'payment_status', 'payer_phone',
            'payment_provider_reference', 'payment_note', 'paid_at', 'created_at',
        )
        read_only_fields = fields


class RestaurantOrderWriteSerializer(serializers.Serializer):
    guest_name = serializers.CharField(max_length=160)
    guest_phone = serializers.CharField(max_length=50, required=False, allow_blank=True, default='')
    guest_email = serializers.EmailField(required=False, allow_blank=True, default='')
    fulfillment = serializers.ChoiceField(
        choices=RestaurantOrder.FULFILLMENT_CHOICES, required=False, default='TAKEAWAY',
    )
    delivery_address = serializers.CharField(max_length=255, required=False, allow_blank=True, default='')
    notes = serializers.CharField(required=False, allow_blank=True, default='')
    payer_phone = serializers.CharField(max_length=20, required=False, allow_blank=True, default='')
    items = serializers.ListField(
        child=serializers.DictField(), min_length=1, max_length=50,
    )

    def validate(self, attrs):
        if not (attrs.get('guest_email') or '').strip() and not (attrs.get('guest_phone') or '').strip():
            raise serializers.ValidationError(
                {'guest_email': 'Indiquez un email ou un téléphone pour recevoir la confirmation.'},
            )
        if attrs.get('fulfillment') == 'DELIVERY' and not (attrs.get('delivery_address') or '').strip():
            raise serializers.ValidationError(
                {'delivery_address': 'Indiquez l’adresse de livraison.'},
            )
        return attrs


def venue_kind_from_category(category):
    name = (getattr(category, 'name', '') or '').lower().strip()
    slug = (getattr(category, 'slug', '') or '').lower().strip()
    blob = f'{name} {slug}'
    if 'traiteur' in blob:
        return 'TRAITEUR'
    if slug == 'bar' or name == 'bar':
        return 'BAR'
    if 'café' in blob or 'cafe' in blob:
        return 'CAFE'
    return 'RESTAURANT'


def get_restaurant_profile(business):
    try:
        return business.restaurant_profile
    except RestaurantProfile.DoesNotExist:
        return None
    except AttributeError:
        return None


DAY_KEYS = ('mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun')


def _parse_hhmm(value):
    try:
        return datetime.strptime(str(value or '').strip(), '%H:%M').time()
    except (TypeError, ValueError):
        return None


def compute_open_now(structured, when=None):
    """True/False si des horaires structurés existent, sinon None (inconnu)."""
    if not structured or not isinstance(structured, dict):
        return None
    now = timezone.localtime(when) if when else timezone.localtime()
    entry = structured.get(DAY_KEYS[now.weekday()])
    if not entry:
        return False
    if not isinstance(entry, dict):
        return None
    open_t = _parse_hhmm(entry.get('open'))
    close_t = _parse_hhmm(entry.get('close'))
    if open_t is None or close_t is None:
        return None
    current = now.time()
    if close_t <= open_t:  # fermeture après minuit
        return current >= open_t or current < close_t
    return open_t <= current < close_t


def _is_food_category(category):
    if not category:
        return False
    if (getattr(category, 'module', '') or '') == 'restaurant':
        return True
    return (getattr(category, 'slug', '') or '').lower() in {
        'restaurant', 'resto', 'cafe', 'café', 'bar', 'traiteur',
    }


def public_restaurant_payload(business, profile=None, menu=None):
    category = getattr(business, 'primary_category', None)
    profile = profile or get_restaurant_profile(business)
    extras = business.extra_attributes or {}
    # Le type de lieu est dérivé de la catégorie (source de vérité) ;
    # le venue_kind du profil ne sert que de repli legacy.
    if _is_food_category(category):
        kind = venue_kind_from_category(category)
    else:
        kind = getattr(profile, 'venue_kind', None) or venue_kind_from_category(category)
    structured = (profile.opening_hours_structured if profile else {}) or {}
    labels = dict(RestaurantProfile.VENUE_KINDS)
    return {
        'id': str(business.id),
        'name': business.name,
        'trade_name': (profile.trade_name if profile else '') or business.name,
        'logo': business.logo or '',
        'description': (profile.description if profile else '') or business.description or '',
        'venue_kind': kind,
        'venue_kind_label': labels.get(kind, 'Restaurant'),
        'cuisine_type': (profile.cuisine_type if profile else '') or extras.get('cuisine_type') or '',
        'seats': profile.seats if profile else None,
        'opening_hours': (profile.opening_hours if profile else '') or extras.get('opening_hours') or '',
        'opening_hours_structured': structured,
        'open_now': compute_open_now(structured),
        'takeaway': profile.takeaway if profile else False,
        'delivery': profile.delivery if profile else bool(extras.get('offers_delivery')),
        'reservations_open': profile.reservations_open if profile else True,
        'price_range': profile.price_range if profile else '',
        'gallery': list(profile.gallery or []) if profile else [],
        'address': business.full_address,
        'province': business.province,
        'commune': business.commune,
        'phone': business.phone,
        'email': business.email,
        'website': business.website,
        'latitude': business.latitude,
        'longitude': business.longitude,
        'category_name': getattr(category, 'name', '') or '',
        'status': profile.status if profile else 'ACTIVE',
        'menu': MenuItemSerializer(menu or [], many=True).data,
    }
