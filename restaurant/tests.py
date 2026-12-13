from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from business_categories.models import BusinessCategory, ModuleKey
from businesses.models import Business
from hotel.models import HotelProfile
from restaurant.models import MenuItem, RestaurantOrder, TableBooking

User = get_user_model()


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class RestaurantModuleTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.root = BusinessCategory.objects.create(
            name='Hôtellerie et tourisme',
            slug='hotellerie-et-tourisme-resto-test',
            module=ModuleKey.HOTEL,
        )
        self.resto_cat = BusinessCategory.objects.create(
            name='Restaurant',
            slug='restaurant-module-test',
            parent=self.root,
            module=ModuleKey.RESTAURANT,
        )
        self.hotel_cat = BusinessCategory.objects.create(
            name='Hôtel',
            slug='hotel-module-test',
            parent=self.root,
            module=ModuleKey.HOTEL,
        )
        self.owner = User.objects.create_user(
            email='resto-owner@test.bi', password='pass', role='BUSINESS_OWNER',
        )
        self.hotel_owner = User.objects.create_user(
            email='hotel-owner-resto@test.bi', password='pass', role='BUSINESS_OWNER',
        )
        self.resto = Business.objects.create(
            owner=self.owner,
            primary_category=self.resto_cat,
            category=self.resto_cat,
            name='Chez Aline Grill',
            email='aline@test.bi',
            is_active=True,
            is_verified=True,
            verification_status='APPROVED',
            commune='Mukaza',
            province='Bujumbura Mairie',
        )
        self.hotel = Business.objects.create(
            owner=self.hotel_owner,
            primary_category=self.hotel_cat,
            category=self.hotel_cat,
            name='Hôtel du Lac',
            email='lac@test.bi',
            is_active=True,
            is_verified=True,
            verification_status='APPROVED',
        )
        HotelProfile.objects.create(business=self.hotel, trade_name='Hôtel du Lac', status='ACTIVE')

    def test_food_child_without_module_becomes_restaurant(self):
        child = BusinessCategory.objects.create(
            name='Café', slug='cafe-inherit-test', parent=self.root,
        )
        self.assertEqual(child.module, ModuleKey.RESTAURANT)

    def test_public_directory_lists_restaurants_not_hotels(self):
        listing = self.client.get('/api/v1/restaurant/public/venues/')
        self.assertEqual(listing.status_code, 200, listing.content)
        names = [row['name'] for row in listing.data]
        self.assertIn('Chez Aline Grill', names)
        self.assertNotIn('Hôtel du Lac', names)

        hidden = self.client.get(f'/api/v1/hotel/public/hotels/{self.resto.id}/')
        self.assertEqual(hidden.status_code, 404)
        hotels = self.client.get('/api/v1/hotel/public/hotels/')
        self.assertEqual(hotels.status_code, 200)
        hotel_names = [row['name'] for row in hotels.data]
        self.assertNotIn('Chez Aline Grill', hotel_names)

    def test_public_directory_filters_ascii_cafe_category(self):
        cafe_category = BusinessCategory.objects.create(
            name='Cafe',
            slug='cafe',
            parent=self.root,
            module=ModuleKey.RESTAURANT,
        )
        cafe = Business.objects.create(
            owner=self.owner,
            primary_category=cafe_category,
            category=cafe_category,
            name='Cafe Central',
            email='central@test.bi',
            is_active=True,
            is_verified=True,
            verification_status='APPROVED',
            commune='Mukaza',
            province='Bujumbura Mairie',
        )

        listing = self.client.get(
            '/api/v1/restaurant/public/venues/',
            {'venue_kind': 'CAFE'},
        )

        self.assertEqual(listing.status_code, 200, listing.content)
        names = [row['name'] for row in listing.data]
        self.assertIn(cafe.name, names)

    def test_restaurant_owner_cannot_open_hotel_pms(self):
        self.client.force_authenticate(self.owner)
        denied = self.client.get('/api/v1/hotel/profile/me/')
        self.assertEqual(denied.status_code, 403)

    def test_manager_profile_menu_and_table_booking(self):
        self.client.force_authenticate(self.owner)
        me = self.client.get('/api/v1/restaurant/profile/me/')
        self.assertEqual(me.status_code, 200, me.content)
        self.assertEqual(me.data['venue_kind'], 'RESTAURANT')

        patched = self.client.patch(
            '/api/v1/restaurant/profile/me/',
            {'cuisine_type': 'Grillades', 'seats': 40, 'reservations_open': True},
            format='json',
        )
        self.assertEqual(patched.status_code, 200, patched.content)
        self.assertEqual(patched.data['cuisine_type'], 'Grillades')

        created = self.client.post(
            '/api/v1/restaurant/menu/',
            {
                'name': 'Brochettes',
                'section': 'plats',
                'price': '12000',
                'is_available': True,
            },
            format='json',
        )
        self.assertEqual(created.status_code, 201, created.content)

        public = self.client.get(f'/api/v1/restaurant/public/venues/{self.resto.id}/')
        self.assertEqual(public.status_code, 200, public.content)
        self.assertEqual(public.data['cuisine_type'], 'Grillades')
        self.assertEqual(len(public.data['menu']), 1)
        self.assertEqual(public.data['menu'][0]['name'], 'Brochettes')

        guest = APIClient()
        booked_for = (timezone.now() + timedelta(days=1)).replace(microsecond=0)
        book = guest.post(
            f'/api/v1/restaurant/public/venues/{self.resto.id}/book/',
            {
                'guest_name': 'Jean Client',
                'guest_phone': '71234567',
                'guest_email': 'jean@test.bi',
                'party_size': 4,
                'booked_for': booked_for.isoformat(),
                'notes': 'Terrasse',
            },
            format='json',
        )
        self.assertEqual(book.status_code, 201, book.content)
        booking_id = book.data['id']
        self.assertEqual(book.data['status'], 'PENDING')

        dash = self.client.get('/api/v1/restaurant/dashboard/')
        self.assertEqual(dash.status_code, 200, dash.content)
        self.assertEqual(dash.data['pending_bookings'], 1)

        confirm = self.client.post(
            f'/api/v1/restaurant/bookings/{booking_id}/confirm/',
            {},
            format='json',
        )
        self.assertEqual(confirm.status_code, 200, confirm.content)
        self.assertEqual(confirm.data['status'], 'CONFIRMED')

    def test_hotel_owner_cannot_open_restaurant_space(self):
        self.client.force_authenticate(self.hotel_owner)
        denied = self.client.get('/api/v1/restaurant/profile/me/')
        self.assertEqual(denied.status_code, 403)

    def test_booking_decisions_notify_guest(self):
        self.client.force_authenticate(self.owner)
        booked_for = timezone.now() + timedelta(days=1)
        confirmed_booking = TableBooking.objects.create(
            restaurant=self.resto,
            guest_name='Client confirmé',
            guest_email='confirmed@test.bi',
            booked_for=booked_for,
        )
        with patch(
            'restaurant.views.notify_reservation_confirmed',
            return_value={'ok': True, 'sent': True, 'type': 'RESERVATION_CONFIRMED'},
        ) as notify_confirmed:
            confirmed = self.client.post(
                f'/api/v1/restaurant/bookings/{confirmed_booking.id}/confirm/',
                {},
                format='json',
            )
        self.assertEqual(confirmed.status_code, 200, confirmed.content)
        notify_confirmed.assert_called_once()

        refused_booking = TableBooking.objects.create(
            restaurant=self.resto,
            guest_name='Client refusé',
            guest_email='refused@test.bi',
            booked_for=booked_for,
        )
        with patch(
            'restaurant.views.notify_reservation_rejected',
            return_value={'ok': True, 'sent': True, 'type': 'RESERVATION_REJECTED'},
        ) as notify_rejected:
            refused = self.client.post(
                f'/api/v1/restaurant/bookings/{refused_booking.id}/refuse/',
                {'manager_note': 'Complet à cette heure'},
                format='json',
            )
        self.assertEqual(refused.status_code, 200, refused.content)
        notify_rejected.assert_called_once_with(
            refused_booking,
            reason='Complet à cette heure',
        )

    # --- Améliorations : protections réservation, horaires, commandes ---

    def _guest_book(self, when, **overrides):
        payload = {
            'guest_name': 'Client Test',
            'guest_phone': '79000001',
            'guest_email': 'client@test.bi',
            'party_size': 2,
            'booked_for': when.isoformat(),
        }
        payload.update(overrides)
        return APIClient().post(
            f'/api/v1/restaurant/public/venues/{self.resto.id}/book/',
            payload,
            format='json',
        )

    def _tomorrow_at(self, hour):
        local = timezone.localtime(timezone.now() + timedelta(days=1))
        return local.replace(hour=hour, minute=0, second=0, microsecond=0)

    def _patch_profile(self, **data):
        self.client.force_authenticate(self.owner)
        patched = self.client.patch(
            '/api/v1/restaurant/profile/me/', data, format='json',
        )
        self.assertEqual(patched.status_code, 200, patched.content)
        return patched

    def test_table_booking_requires_contact(self):
        r = self._guest_book(
            timezone.now() + timedelta(days=1),
            guest_phone='', guest_email='',
        )
        self.assertEqual(r.status_code, 400, r.content)
        self.assertEqual(TableBooking.objects.filter(restaurant=self.resto).count(), 0)

    def test_table_booking_respects_structured_hours(self):
        structured = {
            day: {'open': '11:00', 'close': '14:00'}
            for day in ('mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun')
        }
        self._patch_profile(opening_hours_structured=structured)
        outside = self._guest_book(self._tomorrow_at(18))
        self.assertEqual(outside.status_code, 400, outside.content)
        inside = self._guest_book(self._tomorrow_at(12))
        self.assertEqual(inside.status_code, 201, inside.content)

    def test_table_booking_capacity_per_slot(self):
        self._patch_profile(seats=10)
        when = self._tomorrow_at(19)
        first = self._guest_book(when, party_size=8)
        self.assertEqual(first.status_code, 201, first.content)
        too_big = self._guest_book(when, party_size=4)
        self.assertEqual(too_big.status_code, 400, too_big.content)
        fits = self._guest_book(when, party_size=2)
        self.assertEqual(fits.status_code, 201, fits.content)

    def test_table_booking_throttled(self):
        from django.core.cache import cache

        from config.throttling import RestaurantBookingThrottle

        cache.clear()
        with patch.object(RestaurantBookingThrottle, 'get_rate', return_value='2/hour'):
            self.assertEqual(
                self._guest_book(timezone.now() + timedelta(days=2)).status_code, 201,
            )
            self.assertEqual(
                self._guest_book(timezone.now() + timedelta(days=3)).status_code, 201,
            )
            self.assertEqual(
                self._guest_book(timezone.now() + timedelta(days=4)).status_code, 429,
            )

    def _create_menu_item(self, name='Brochettes', price='12000', **over):
        self.client.force_authenticate(self.owner)
        payload = {'name': name, 'section': 'plats', 'price': price, 'is_available': True}
        payload.update(over)
        created = self.client.post('/api/v1/restaurant/menu/', payload, format='json')
        self.assertEqual(created.status_code, 201, created.content)
        return created.data

    def test_public_order_recomputes_prices_and_payment(self):
        brochettes = self._create_menu_item('Brochettes', '12000')
        frites = self._create_menu_item('Frites', '3000')
        r = APIClient().post(
            f'/api/v1/restaurant/public/venues/{self.resto.id}/orders/',
            {
                'guest_name': 'Aline Client',
                'guest_phone': '79000001',
                'fulfillment': 'TAKEAWAY',
                'payer_phone': '79000001',
                # Prix truqué côté client : le serveur doit ignorer « price ».
                'items': [
                    {'menu_item': brochettes['id'], 'quantity': 2, 'price': '1'},
                    {'menu_item': frites['id'], 'quantity': 1},
                ],
            },
            format='json',
        )
        self.assertEqual(r.status_code, 201, r.content)
        self.assertTrue(r.data['reference'].startswith('CMD-'))
        self.assertEqual(str(r.data['total_amount']), '27000.00')
        self.assertEqual(r.data['payment_status'], 'AWAITING_PIN')
        self.assertTrue(r.data['payment_token'])

        confirm = APIClient().post(
            f"/api/v1/restaurant/public/orders/{r.data['id']}/confirm-payment/",
            {'payment_token': r.data['payment_token']},
            format='json',
        )
        self.assertEqual(confirm.status_code, 200, confirm.content)
        self.assertEqual(confirm.data['order']['payment_status'], 'PAID')

        self.client.force_authenticate(self.owner)
        confirmed = self.client.post(
            f"/api/v1/restaurant/orders/{r.data['id']}/confirm/", {}, format='json',
        )
        self.assertEqual(confirmed.status_code, 200, confirmed.content)
        fulfilled = self.client.post(
            f"/api/v1/restaurant/orders/{r.data['id']}/fulfill/", {}, format='json',
        )
        self.assertEqual(fulfilled.status_code, 200, fulfilled.content)
        self.assertEqual(RestaurantOrder.objects.get(pk=r.data['id']).status, 'FULFILLED')

    def test_public_order_rejects_unknown_or_unavailable_item(self):
        pizza = self._create_menu_item('Pizza', '15000', is_available=False)
        base = {
            'guest_name': 'Client',
            'guest_phone': '79000001',
            'fulfillment': 'TAKEAWAY',
        }
        unavailable = APIClient().post(
            f'/api/v1/restaurant/public/venues/{self.resto.id}/orders/',
            {**base, 'items': [{'menu_item': pizza['id'], 'quantity': 1}]},
            format='json',
        )
        self.assertEqual(unavailable.status_code, 400, unavailable.content)
        unknown = APIClient().post(
            f'/api/v1/restaurant/public/venues/{self.resto.id}/orders/',
            {**base, 'items': [{'menu_item': '00000000-0000-0000-0000-000000000099', 'quantity': 1}]},
            format='json',
        )
        self.assertEqual(unknown.status_code, 400, unknown.content)
        self.assertEqual(RestaurantOrder.objects.filter(restaurant=self.resto).count(), 0)

    def test_public_order_delivery_requires_delivery_enabled(self):
        brochettes = self._create_menu_item()
        r = APIClient().post(
            f'/api/v1/restaurant/public/venues/{self.resto.id}/orders/',
            {
                'guest_name': 'Client',
                'guest_phone': '79000001',
                'fulfillment': 'DELIVERY',
                'delivery_address': 'Rohero, Bujumbura',
                'items': [{'menu_item': brochettes['id'], 'quantity': 1}],
            },
            format='json',
        )
        self.assertEqual(r.status_code, 400, r.content)

    def test_public_directory_search_by_dish_and_pagination(self):
        self._create_menu_item('Pizza Margherita', '15000')
        found = self.client.get('/api/v1/restaurant/public/venues/', {'q': 'Pizza'})
        self.assertEqual(found.status_code, 200, found.content)
        self.assertIn('Chez Aline Grill', [row['name'] for row in found.data])
        page = self.client.get(
            '/api/v1/restaurant/public/venues/', {'limit': 1, 'offset': 5},
        )
        self.assertEqual(page.status_code, 200, page.content)
        self.assertEqual(page.data, [])

    def test_open_now_kind_derived_and_menu_image_tags(self):
        self._create_menu_item(
            'Salade César', '9000',
            image='https://example.test/cesar.jpg', tags=['vegetarian'],
        )
        structured = {
            day: {'open': '00:00', 'close': '23:59'}
            for day in ('mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun')
        }
        # venue_kind du profil volontairement faux : la catégorie prime.
        self._patch_profile(venue_kind='BAR', opening_hours_structured=structured)
        detail = APIClient().get(f'/api/v1/restaurant/public/venues/{self.resto.id}/')
        self.assertEqual(detail.status_code, 200, detail.content)
        self.assertEqual(detail.data['venue_kind'], 'RESTAURANT')
        self.assertTrue(detail.data['open_now'])
        self.assertEqual(detail.data['menu'][0]['image'], 'https://example.test/cesar.jpg')
        self.assertEqual(detail.data['menu'][0]['tags'], ['vegetarian'])

    def test_restaurant_root_not_registrable_alone(self):
        from business_categories.services_sector import resolve_registration_category

        root, _ = BusinessCategory.objects.get_or_create(
            slug='restauration',
            defaults={'name': 'Restauration', 'module': ModuleKey.RESTAURANT},
        )
        _cat, error = resolve_registration_category(root)
        self.assertIsNotNone(error)

    def test_profile_price_range_and_gallery_public(self):
        self._patch_profile(
            price_range='2',
            gallery=['https://example.test/resto-1.jpg', 'https://example.test/resto-2.jpg'],
        )
        detail = APIClient().get(f'/api/v1/restaurant/public/venues/{self.resto.id}/')
        self.assertEqual(detail.status_code, 200, detail.content)
        self.assertEqual(detail.data['price_range'], '2')
        self.assertEqual(
            detail.data['gallery'],
            ['https://example.test/resto-1.jpg', 'https://example.test/resto-2.jpg'],
        )

    def test_public_pay_order_and_manager_refuse(self):
        brochettes = self._create_menu_item('Brochettes', '10000')
        created = APIClient().post(
            f'/api/v1/restaurant/public/venues/{self.resto.id}/orders/',
            {
                'guest_name': 'Client Différé',
                'guest_phone': '79000002',
                'fulfillment': 'TAKEAWAY',
                'items': [{'menu_item': brochettes['id'], 'quantity': 1}],
            },
            format='json',
        )
        self.assertEqual(created.status_code, 201, created.content)
        self.assertEqual(created.data['payment_status'], 'UNPAID')

        paid = APIClient().post(
            f"/api/v1/restaurant/public/orders/{created.data['id']}/pay/",
            {'payer_phone': '79000002', 'payment_token': created.data['payment_token']},
            format='json',
        )
        self.assertEqual(paid.status_code, 200, paid.content)
        self.assertTrue(paid.data['ok'])
        self.assertEqual(paid.data['order']['payment_status'], 'AWAITING_PIN')

        self.client.force_authenticate(self.owner)
        refused = self.client.post(
            f"/api/v1/restaurant/orders/{created.data['id']}/refuse/", {}, format='json',
        )
        self.assertEqual(refused.status_code, 200, refused.content)
        self.assertEqual(refused.data['status'], 'REFUSED')

    def test_seed_categories_creates_autonomous_restaurant_root(self):
        from django.core.management import call_command

        call_command('seed_categories')
        restauration = BusinessCategory.objects.get(slug='restauration')
        self.assertIsNone(restauration.parent_id)
        self.assertEqual(restauration.module, ModuleKey.RESTAURANT)
        child_slugs = set(
            BusinessCategory.objects.filter(parent=restauration).values_list('slug', flat=True)
        )
        self.assertTrue({'restaurant', 'bar', 'cafe', 'traiteur'}.issubset(child_slugs))
