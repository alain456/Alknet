"""Throttling DRF — assoupli pour la SPA publique (listes GET)."""
from django.conf import settings
from rest_framework.throttling import AnonRateThrottle, UserRateThrottle, ScopedRateThrottle, SimpleRateThrottle
from rest_framework.exceptions import Throttled


class SoftAnonRateThrottle(AnonRateThrottle):
    """En DEBUG : pas de limite anon (évite 429 en navigation locale)."""

    def allow_request(self, request, view):
        if settings.DEBUG:
            return True
        return super().allow_request(request, view)


class SoftUserRateThrottle(UserRateThrottle):
    """En DEBUG : limite très haute pour staff / clients connectés."""

    def allow_request(self, request, view):
        if settings.DEBUG:
            return True
        return super().allow_request(request, view)


class LoginRateThrottle(AnonRateThrottle):
    """Throttle spécifique pour les tentatives de login."""
    scope = 'login'
    rate = '5/min'

    def get_cache_key(self, request, view):
        # Throttle par IP pour prévenir brute force
        ident = self.get_ident(request)
        return f'login_throttle:{ident}'


class AppointmentCreateThrottle(UserRateThrottle):
    """Throttle pour la création de rendez-vous."""
    scope = 'appointment_create'
    rate = '20/hour'

    def get_cache_key(self, request, view):
        # Throttle par utilisateur
        if request.user and request.user.is_authenticated:
            ident = request.user.id
        else:
            ident = self.get_ident(request)
        return f'appointment_create:{ident}'


class BusinessRegistrationThrottle(AnonRateThrottle):
    """Throttle pour l'inscription d'entreprises."""
    scope = 'business_registration'
    rate = '3/hour'

    def get_cache_key(self, request, view):
        ident = self.get_ident(request)
        return f'business_registration:{ident}'


class ServicesPublicThrottle(ScopedRateThrottle):
    """Throttle pour les endpoints publics services."""
    scope = 'services_public'


class BurundiPayThrottle(ScopedRateThrottle):
    """Throttle pour les endpoints de paiement."""
    scope = 'burundipay'


class HotelBookingThrottle(SimpleRateThrottle):
    """Throttle strict pour la création publique de réservations hôtel.

    Protège contre le spam de réservations (créations en base, initiations
    BurundiPay et emails) bien en deçà du throttle anon global.
    Par IP pour les invités, par utilisateur pour les connectés.
    NB : SimpleRateThrottle (scope de classe) et non ScopedRateThrottle,
    qui lit le scope sur la vue (`throttle_scope`).
    """
    scope = 'hotel_booking'

    def get_cache_key(self, request, view):
        if request.user and request.user.is_authenticated:
            ident = f'user-{request.user.id}'
        else:
            ident = self.get_ident(request)
        return self.cache_format % {'scope': self.scope, 'ident': ident}


class RestaurantBookingThrottle(SimpleRateThrottle):
    """Throttle strict pour les endpoints publics restaurant
    (réservation de table, commande en ligne) : anti-spam créations/emails."""
    scope = 'restaurant_booking'

    def get_cache_key(self, request, view):
        if request.user and request.user.is_authenticated:
            ident = f'user-{request.user.id}'
        else:
            ident = self.get_ident(request)
        return self.cache_format % {'scope': self.scope, 'ident': ident}


class UserRoleBasedThrottle(UserRateThrottle):
    """Throttle basé sur le rôle de l'utilisateur."""

    def get_cache_key(self, request, view):
        user = getattr(request, 'user', None)
        if user and user.is_authenticated:
            ident = f'user:{user.id}:{user.role}'
        else:
            ident = self.get_ident(request)
        return f'role_throttle:{ident}'

    def get_rate(self):
        user = getattr(self.request, 'user', None)
        if not user or not user.is_authenticated:
            return '100/hour'

        # Rates par rôle
        role_rates = {
            'SUPER_ADMIN': '2000/hour',
            'PLATFORM_FINANCE': '1000/hour',
            'PLATFORM_MODERATION': '800/hour',
            'BUSINESS_OWNER': '500/hour',
            'PROFESSIONAL': '300/hour',
            'CUSTOMER': '200/hour',
        }

        return role_rates.get(user.role, '200/hour')

    def allow_request(self, request, view):
        self.request = request
        return super().allow_request(request, view)


class BurstRateThrottle(AnonRateThrottle):
    """Throttle pour les pics de trafic (burst)."""

    def get_cache_key(self, request, view):
        # Burst key distinct du rate normal
        ident = self.get_ident(request)
        return f'burst_throttle:{ident}'

