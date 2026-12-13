from datetime import timedelta
from decimal import Decimal

from restaurant.notifications import notify_order_requested, notify_order_status, notify_reservation_requested, notify_reservation_confirmed, notify_reservation_rejected

from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action, api_view, permission_classes, throttle_classes
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from business_categories.food_service import is_restaurant_business
from businesses.models import Business
from businesses.subscription import filter_businesses_with_active_subscription
from config.throttling import RestaurantBookingThrottle

from .models import MenuItem, RestaurantOrder, RestaurantProfile, TableBooking, next_order_reference
from .permissions import IsRestaurantManager, require_restaurant
from .serializers import (
    DAY_KEYS,
    MenuItemSerializer,
    RestaurantOrderSerializer,
    RestaurantOrderWriteSerializer,
    RestaurantProfileSerializer,
    TableBookingSerializer,
    TableBookingWriteSerializer,
    _parse_hhmm,
    get_restaurant_profile,
    public_restaurant_payload,
    venue_kind_from_category,
)


def ensure_profile(business):
    extras = business.extra_attributes or {}
    defaults = {
        'trade_name': business.name,
        'venue_kind': venue_kind_from_category(business.primary_category),
        'cuisine_type': extras.get('cuisine_type') or '',
        'opening_hours': extras.get('opening_hours') or '',
        'description': business.description or '',
        'delivery': bool(extras.get('offers_delivery')),
    }
    profile, _ = RestaurantProfile.objects.get_or_create(business=business, defaults=defaults)
    return profile


def restaurant_directory_qs():
    qs = Business.objects.filter(
        is_active=True,
        is_verified=True,
        verification_status='APPROVED',
    ).select_related('primary_category', 'primary_category__parent', 'restaurant_profile')
    qs = filter_businesses_with_active_subscription(qs)
    qs = qs.filter(
        Q(primary_category__module='restaurant')
        | Q(primary_category__slug__in=['restaurant', 'resto', 'cafe', 'café', 'bar', 'traiteur'])
    )
    return qs.exclude(restaurant_profile__status__in=['SUSPENDED', 'CLOSED'])


@api_view(['GET', 'PATCH'])
@permission_classes([IsAuthenticated, IsRestaurantManager])
def profile_me(request):
    business = require_restaurant(request)
    profile = ensure_profile(business)
    if request.method == 'PATCH':
        ser = RestaurantProfileSerializer(profile, data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        ser.save()
        profile.refresh_from_db()
    data = RestaurantProfileSerializer(profile).data
    data['business_id'] = str(business.id)
    data['business_name'] = business.name
    data['logo'] = business.logo or ''
    data['address'] = business.full_address
    data['phone'] = business.phone
    data['email'] = business.email
    data['website'] = business.website
    data['latitude'] = business.latitude
    data['longitude'] = business.longitude
    data['category_name'] = getattr(business.primary_category, 'name', '') or ''
    return Response(data)


@api_view(['GET'])
@permission_classes([IsAuthenticated, IsRestaurantManager])
def dashboard(request):
    business = require_restaurant(request)
    ensure_profile(business)
    now = timezone.now()
    bookings = TableBooking.objects.filter(restaurant=business)
    pending = bookings.filter(status='PENDING').count()
    upcoming = bookings.filter(
        status='CONFIRMED', booked_for__gte=now, booked_for__lt=now + timedelta(days=7),
    ).count()
    menu_count = MenuItem.objects.filter(restaurant=business, is_available=True).count()
    pending_orders = RestaurantOrder.objects.filter(restaurant=business, status='PENDING').count()
    today = bookings.filter(booked_for__date=now.date()).exclude(status='CANCELLED').count()
    recent = bookings.order_by('-created_at')[:8]
    return Response({
        'name': business.name,
        'pending_bookings': pending,
        'pending_orders': pending_orders,
        'upcoming_week': upcoming,
        'menu_items': menu_count,
        'today_covers': today,
        'recent': TableBookingSerializer(recent, many=True).data,
    })


class MenuItemViewSet(viewsets.ModelViewSet):
    serializer_class = MenuItemSerializer
    permission_classes = [IsAuthenticated, IsRestaurantManager]

    def get_queryset(self):
        return MenuItem.objects.filter(restaurant=require_restaurant(self.request))

    def perform_create(self, serializer):
        serializer.save(restaurant=require_restaurant(self.request))


class TableBookingViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = TableBookingSerializer
    permission_classes = [IsAuthenticated, IsRestaurantManager]

    def get_queryset(self):
        qs = TableBooking.objects.filter(restaurant=require_restaurant(self.request))
        status_filter = (self.request.query_params.get('status') or '').upper()
        if status_filter in dict(TableBooking.STATUS_CHOICES):
            qs = qs.filter(status=status_filter)
        return qs

    @action(detail=True, methods=['post'])
    def confirm(self, request, pk=None):
        booking = self.get_object()
        if booking.status != 'PENDING':
            raise ValidationError('Seule une demande en attente peut être confirmée.')
        booking.status = 'CONFIRMED'
        booking.manager_note = (request.data.get('manager_note') or booking.manager_note or '')[:2000]
        booking.save(update_fields=['status', 'manager_note', 'updated_at'])
        email_result = notify_reservation_confirmed(booking)
        return Response({
            **TableBookingSerializer(booking).data,
            'email_notification': email_result,
        })

    @action(detail=True, methods=['post'])
    def refuse(self, request, pk=None):
        booking = self.get_object()
        if booking.status != 'PENDING':
            raise ValidationError('Seule une demande en attente peut être refusée.')
        booking.status = 'REFUSED'
        booking.manager_note = (request.data.get('manager_note') or '').strip() or booking.manager_note
        booking.save(update_fields=['status', 'manager_note', 'updated_at'])
        email_result = notify_reservation_rejected(booking, reason=booking.manager_note)
        return Response({
            **TableBookingSerializer(booking).data,
            'email_notification': email_result,
        })

    @action(detail=True, methods=['post'])
    def cancel(self, request, pk=None):
        booking = self.get_object()
        if booking.status in ('REFUSED', 'CANCELLED'):
            raise ValidationError('Cette réservation est déjà close.')
        booking.status = 'CANCELLED'
        booking.manager_note = (request.data.get('manager_note') or booking.manager_note or '')[:2000]
        booking.save(update_fields=['status', 'manager_note', 'updated_at'])
        return Response(TableBookingSerializer(booking).data)


class RestaurantOrderViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = RestaurantOrderSerializer
    permission_classes = [IsAuthenticated, IsRestaurantManager]

    def get_queryset(self):
        qs = RestaurantOrder.objects.filter(restaurant=require_restaurant(self.request))
        status_filter = (self.request.query_params.get('status') or '').upper()
        if status_filter in dict(RestaurantOrder.STATUS_CHOICES):
            qs = qs.filter(status=status_filter)
        return qs

    def _set_status(self, order, new_status):
        order.status = new_status
        order.save(update_fields=['status', 'updated_at'])
        email_result = notify_order_status(order)
        return Response({
            **RestaurantOrderSerializer(order).data,
            'email_notification': email_result,
        })

    @action(detail=True, methods=['post'])
    def confirm(self, request, pk=None):
        order = self.get_object()
        if order.status != 'PENDING':
            raise ValidationError('Seule une commande en attente peut être confirmée.')
        return self._set_status(order, 'CONFIRMED')

    @action(detail=True, methods=['post'])
    def refuse(self, request, pk=None):
        order = self.get_object()
        if order.status != 'PENDING':
            raise ValidationError('Seule une commande en attente peut être refusée.')
        return self._set_status(order, 'REFUSED')

    @action(detail=True, methods=['post'])
    def cancel(self, request, pk=None):
        order = self.get_object()
        if order.status in ('REFUSED', 'CANCELLED', 'FULFILLED'):
            raise ValidationError('Cette commande est déjà close.')
        return self._set_status(order, 'CANCELLED')

    @action(detail=True, methods=['post'])
    def fulfill(self, request, pk=None):
        order = self.get_object()
        if order.status != 'CONFIRMED':
            raise ValidationError('Seule une commande confirmée peut être terminée.')
        return self._set_status(order, 'FULFILLED')


@api_view(['GET'])
@permission_classes([AllowAny])
def public_venues(request):
    qs = restaurant_directory_qs()
    q = (request.query_params.get('q') or '').strip()
    destination = (request.query_params.get('destination') or '').strip()
    kind = (request.query_params.get('venue_kind') or '').strip().upper()
    if q:
        qs = qs.filter(
            Q(name__icontains=q)
            | Q(description__icontains=q)
            | Q(restaurant_profile__trade_name__icontains=q)
            | Q(restaurant_profile__cuisine_type__icontains=q)
            | Q(menu_items__name__icontains=q)
        ).distinct()
    if destination:
        qs = qs.filter(
            Q(province__icontains=destination)
            | Q(commune__icontains=destination)
            | Q(zone__icontains=destination)
            | Q(quartier__icontains=destination)
            | Q(address__icontains=destination)
        )
    if kind in dict(RestaurantProfile.VENUE_KINDS):
        slug_by_kind = {
            'RESTAURANT': ('restaurant', 'resto'),
            'BAR': ('bar',),
            'CAFE': ('cafe', 'café'),
            'TRAITEUR': ('traiteur',),
        }
        fallback_kind = Q(primary_category__slug__in=slug_by_kind.get(kind, ()))
        qs = qs.filter(
            Q(restaurant_profile__venue_kind=kind)
            | (Q(restaurant_profile__isnull=True) & fallback_kind)
        )
    try:
        limit = min(max(int(request.query_params.get('limit') or 80), 1), 200)
    except (TypeError, ValueError):
        limit = 80
    try:
        offset = max(int(request.query_params.get('offset') or 0), 0)
    except (TypeError, ValueError):
        offset = 0
    rows = []
    for business in qs.order_by('name')[offset:offset + limit]:
        if not is_restaurant_business(business):
            continue
        rows.append(public_restaurant_payload(business, get_restaurant_profile(business)))
    return Response(rows)


@api_view(['GET'])
@permission_classes([AllowAny])
def public_venue_detail(request, venue_id):
    business = get_object_or_404(
        restaurant_directory_qs(),
        pk=venue_id,
    )
    if not is_restaurant_business(business):
        return Response({'detail': 'Introuvable.'}, status=status.HTTP_404_NOT_FOUND)
    menu = MenuItem.objects.filter(restaurant=business, is_available=True)
    return Response(public_restaurant_payload(
        business, get_restaurant_profile(business), menu,
    ))


def _validate_booking_within_hours(profile, booked_for):
    """Si des horaires structurés sont publiés, la réservation doit les respecter."""
    structured = (getattr(profile, 'opening_hours_structured', None) or {}) if profile else {}
    if not structured or not isinstance(structured, dict):
        return
    local = timezone.localtime(booked_for)
    entry = structured.get(DAY_KEYS[local.weekday()])
    if not entry:
        raise ValidationError({'booked_for': 'L’établissement est fermé ce jour-là.'})
    if not isinstance(entry, dict):
        return
    open_t = _parse_hhmm(entry.get('open'))
    close_t = _parse_hhmm(entry.get('close'))
    if open_t is None or close_t is None:
        return
    current = local.time()
    if close_t <= open_t:  # fermeture après minuit
        inside = current >= open_t or current < close_t
    else:
        inside = open_t <= current < close_t
    if not inside:
        raise ValidationError({
            'booked_for': f'Hors des heures d’ouverture ({entry.get("open")} – {entry.get("close")}).',
        })


def _validate_booking_capacity(business, profile, booked_for, party):
    """Plafond de convives par créneau (±2 h) selon le nombre de places."""
    seats = getattr(profile, 'seats', None) if profile else None
    if not seats:
        return
    window_start = booked_for - timedelta(hours=2)
    window_end = booked_for + timedelta(hours=2)
    booked = (
        TableBooking.objects.filter(
            restaurant=business,
            status__in=('PENDING', 'CONFIRMED'),
            booked_for__gte=window_start,
            booked_for__lt=window_end,
        ).values_list('party_size', flat=True)
    )
    taken = sum(size or 0 for size in booked)
    if taken + party > seats:
        raise ValidationError({
            'booked_for': 'Plus de place disponible sur ce créneau. Choisissez un autre horaire ou appelez l’établissement.',
        })


@api_view(['POST'])
@permission_classes([AllowAny])
@throttle_classes([RestaurantBookingThrottle])
def public_book(request, venue_id):
    business = get_object_or_404(restaurant_directory_qs(), pk=venue_id)
    if not is_restaurant_business(business):
        return Response({'detail': 'Introuvable.'}, status=status.HTTP_404_NOT_FOUND)
    profile = get_restaurant_profile(business)
    if profile and not profile.reservations_open:
        raise ValidationError('Les réservations de table sont fermées pour le moment.')
    ser = TableBookingWriteSerializer(data=request.data)
    ser.is_valid(raise_exception=True)
    booked_for = ser.validated_data['booked_for']
    if booked_for < timezone.now() - timedelta(minutes=5):
        raise ValidationError({'booked_for': 'Choisissez une date et une heure à venir.'})
    party = ser.validated_data.get('party_size') or 2
    if party < 1 or party > 40:
        raise ValidationError({'party_size': 'Le nombre de convives doit être entre 1 et 40.'})
    _validate_booking_within_hours(profile, booked_for)
    _validate_booking_capacity(business, profile, booked_for, party)
    user = request.user if request.user.is_authenticated else None
    booking = TableBooking.objects.create(
        restaurant=business,
        user=user,
        **ser.validated_data,
    )
    # Envoi de l'email de demande de réservation
    notify_reservation_requested(booking)
    return Response(TableBookingSerializer(booking).data, status=status.HTTP_201_CREATED)


# ---------------------------------------------------------------------------
# Commandes en ligne (menu → panier → paiement BurundiPay)
# ---------------------------------------------------------------------------

def _parse_order_items(business, raw_items):
    """Relit chaque article en base : prix et disponibilité font foi côté serveur."""
    seen_ids = {}
    for entry in raw_items or []:
        if not isinstance(entry, dict):
            raise ValidationError({'items': 'Article invalide.'})
        item_id = entry.get('menu_item') or entry.get('id')
        if not item_id:
            raise ValidationError({'items': 'Article manquant.'})
        try:
            quantity = int(entry.get('quantity') or 1)
        except (TypeError, ValueError):
            raise ValidationError({'items': 'Quantité invalide.'}) from None
        if quantity < 1 or quantity > 50:
            raise ValidationError({'items': 'Quantité entre 1 et 50 par article.'})
        key = str(item_id)
        seen_ids[key] = seen_ids.get(key, 0) + quantity
        if seen_ids[key] > 50:
            raise ValidationError({'items': 'Quantité entre 1 et 50 par article.'})

    menu_items = {
        str(item.pk): item
        for item in MenuItem.objects.filter(
            restaurant=business, pk__in=list(seen_ids.keys()),
        )
    }
    snapshot = []
    total = Decimal('0')
    currency = None
    for item_id, quantity in seen_ids.items():
        item = menu_items.get(item_id)
        if item is None:
            raise ValidationError({'items': 'Article inconnu du menu.'})
        if not item.is_available:
            raise ValidationError({'items': f'« {item.name} » n’est plus disponible.'})
        if currency is None:
            currency = item.currency or 'BIF'
        elif (item.currency or 'BIF') != currency:
            raise ValidationError({'items': 'Devises différentes dans la commande.'})
        line_total = (item.price * quantity).quantize(Decimal('0.01'))
        total += line_total
        snapshot.append({
            'menu_item': str(item.pk),
            'name': item.name,
            'price': str(item.price),
            'quantity': quantity,
            'line_total': str(line_total),
        })
    return snapshot, total, (currency or 'BIF')


def _order_payment_payload(order, payment_result=None):
    data = RestaurantOrderSerializer(order).data
    # Jeton de possession remis uniquement à la création : il autorise
    # le client invité à relancer/confirmer le paiement de SA commande.
    data['payment_token'] = order.payment_token
    if payment_result:
        data['payment'] = {
            'ok': payment_result.get('ok'),
            'message': payment_result.get('message') or '',
            'stub_mode': payment_result.get('stub_mode'),
            'provider_reference': payment_result.get('provider_reference', order.payment_provider_reference),
            'amount_bif': payment_result.get('amount_bif'),
        }
    return data


@api_view(['POST'])
@permission_classes([AllowAny])
@throttle_classes([RestaurantBookingThrottle])
def public_create_order(request, venue_id):
    business = get_object_or_404(restaurant_directory_qs(), pk=venue_id)
    if not is_restaurant_business(business):
        return Response({'detail': 'Introuvable.'}, status=status.HTTP_404_NOT_FOUND)
    ser = RestaurantOrderWriteSerializer(data=request.data)
    ser.is_valid(raise_exception=True)
    data = ser.validated_data

    profile = get_restaurant_profile(business)
    if data['fulfillment'] == 'DELIVERY' and profile is not None and not profile.delivery:
        raise ValidationError({'fulfillment': 'La livraison n’est pas proposée par cet établissement.'})

    items, total, currency = _parse_order_items(business, data['items'])
    user = request.user if request.user.is_authenticated else None

    with transaction.atomic():
        locked = Business.objects.select_for_update().get(pk=business.pk)
        order = RestaurantOrder.objects.create(
            restaurant=locked,
            user=user,
            reference=next_order_reference(locked),
            guest_name=data['guest_name'],
            guest_phone=data.get('guest_phone') or '',
            guest_email=data.get('guest_email') or '',
            items=items,
            total_amount=total,
            currency=currency,
            fulfillment=data['fulfillment'],
            delivery_address=data.get('delivery_address') or '',
            notes=data.get('notes') or '',
        )

    payment_result = None
    payer_phone = (data.get('payer_phone') or '').strip()
    if payer_phone and total > 0:
        from .payment import initiate_order_payment
        payment_result = initiate_order_payment(order, payer_phone)
        order.refresh_from_db()

    notify_order_requested(order)
    return Response(
        _order_payment_payload(order, payment_result),
        status=status.HTTP_201_CREATED,
    )


def _get_order_for_payment(request, order_id):
    order = RestaurantOrder.objects.select_related('restaurant').filter(id=order_id).first()
    if not order:
        return None
    from businesses.payment_access import can_pay_object
    if not can_pay_object(request, order, owner_fields=('user',), business_attr='restaurant'):
        return None
    return order


@api_view(['POST'])
@permission_classes([AllowAny])
@throttle_classes([RestaurantBookingThrottle])
def public_pay_order(request, order_id):
    """Initie / relance le paiement BurundiPay d'une commande."""
    from businesses import burundipay as burundipay_client

    from .payment import initiate_order_payment

    order = _get_order_for_payment(request, order_id)
    if not order:
        return Response({'detail': 'Commande introuvable.'}, status=status.HTTP_404_NOT_FOUND)
    payer_phone = (request.data.get('payer_phone') or request.data.get('phone') or '').strip()
    if not payer_phone:
        return Response({'error': 'payer_phone (BurundiPay) requis.'}, status=400)
    result = initiate_order_payment(order, payer_phone)
    order.refresh_from_db()
    return Response({
        'ok': result.get('ok'),
        'already_paid': result.get('already_paid', False),
        'message': result.get('message') or '',
        'detail': result.get('message') or 'Paiement impossible.',
        'stub_mode': result.get('stub_mode', burundipay_client.is_stub_mode()),
        'amount_bif': result.get('amount_bif'),
        'currency': result.get('currency', order.currency),
        'order': RestaurantOrderSerializer(order).data,
    }, status=status.HTTP_200_OK if result.get('ok') else status.HTTP_400_BAD_REQUEST)


@api_view(['POST'])
@permission_classes([AllowAny])
@throttle_classes([RestaurantBookingThrottle])
def public_confirm_order_payment(request, order_id):
    """Confirme le paiement (simulation PIN en stub, synchro en live)."""
    from .payment import confirm_order_payment_stub

    order = _get_order_for_payment(request, order_id)
    if not order:
        return Response({'detail': 'Commande introuvable.'}, status=status.HTTP_404_NOT_FOUND)
    result = confirm_order_payment_stub(order)
    order.refresh_from_db()
    return Response({
        'ok': result.get('ok'),
        'message': result.get('message') or '',
        'detail': result.get('message') or 'Confirmation impossible.',
        'order': RestaurantOrderSerializer(order).data,
    }, status=status.HTTP_200_OK if result.get('ok') else status.HTTP_400_BAD_REQUEST)
