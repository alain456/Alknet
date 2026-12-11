"""Logements nommés Isoko Hub : sections, slug, calendrier, extras.

Même patron que hotel/tests.py (Business + HotelProfile publics).
"""
from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from businesses.models import Business, BusinessCategory

from .models import HotelProfile, HotelService, RatePlan, Reservation, Room, RoomType

User = get_user_model()


class NamedRoomsTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        cat = BusinessCategory.objects.create(name='Hôtel', slug='hotel-named-rooms')
        owner = User.objects.create_user(
            email='owner-named@hotel.test', password='pass', role='BUSINESS_OWNER',
        )
        self.hotel = Business.objects.create(
            owner=owner, primary_category=cat, category=cat,
            name='Hôtel Nommé Test', email='named@hotel.test',
            is_active=True, is_verified=True,
        )
        HotelProfile.objects.get_or_create(
            business=self.hotel,
            defaults={'trade_name': 'Hôtel Nommé Test', 'status': 'ACTIVE'},
        )
        self.villa_type = RoomType.objects.create(
            hotel=self.hotel, name='Villa 2 chambres', category='Villas',
            category_description='Nos villas privées face au lac.',
            base_price=Decimal('400000'), capacity_adults=4, capacity_children=2,
            bedrooms_count=2, bed_configuration='2 lits king size',
            highlights=['Piscine privée', 'Vue panoramique'],
            is_active=True,
        )
        self.bungalow_type = RoomType.objects.create(
            hotel=self.hotel, name='Bungalow', category='Bungalows',
            base_price=Decimal('180000'), capacity_adults=3, capacity_children=1,
            bedrooms_count=1, bed_configuration='1 lit king size + 1 lit simple',
            is_active=True,
        )
        RatePlan.objects.create(
            hotel=self.hotel, room_type=self.villa_type, name='Standard',
            price_per_night=Decimal('450000'), currency='BIF', is_active=True,
        )
        RatePlan.objects.create(
            hotel=self.hotel, room_type=self.bungalow_type, name='Standard',
            price_per_night=Decimal('200000'), currency='BIF', is_active=True,
        )
        self.villa = Room.objects.create(
            hotel=self.hotel, room_type=self.villa_type, number='V1',
            name='Villa Hibiscus', tagline='Villa privée avec piscine et vue lac',
            operational_status='AVAILABLE', housekeeping_status='READY',
            is_active=True,
        )
        self.bungalow = Room.objects.create(
            hotel=self.hotel, room_type=self.bungalow_type, number='B1',
            name='Suite Lac', tagline='Bungalow sur pilotis',
            operational_status='AVAILABLE', housekeeping_status='READY',
            is_active=True,
        )
        self.breakfast = HotelService.objects.create(
            hotel=self.hotel, name='Petit-déjeuner renforcé', unit='par personne',
            unit_price=Decimal('25000'), currency='BIF', is_active=True,
        )

    def test_named_room_slug_and_display_name(self):
        self.assertEqual(self.villa.slug, 'villa-hibiscus')
        self.assertEqual(self.villa.display_name, 'Villa Hibiscus')
        unnamed = Room.objects.create(
            hotel=self.hotel, room_type=self.bungalow_type, number='B2',
            operational_status='AVAILABLE', housekeeping_status='READY', is_active=True,
        )
        self.assertEqual(unnamed.slug, 'chambre-b2')
        self.assertEqual(unnamed.display_name, 'Chambre B2')

    def test_public_detail_groups_sections_with_from_price(self):
        response = self.client.get(f'/api/v1/hotel/public/hotels/{self.hotel.id}/')
        self.assertEqual(response.status_code, 200, response.content)
        sections = {s['category']: s for s in response.data['room_sections']}
        self.assertEqual(set(sections), {'Villas', 'Bungalows'})
        villa = sections['Villas']
        self.assertEqual(villa['rooms_count'], 1)
        self.assertEqual(villa['description'], 'Nos villas privées face au lac.')
        self.assertEqual(villa['from_price'], '450000.00')
        room = villa['rooms'][0]
        self.assertEqual(room['display_name'], 'Villa Hibiscus')
        self.assertEqual(room['slug'], 'villa-hibiscus')
        self.assertEqual(room['tagline'], 'Villa privée avec piscine et vue lac')
        self.assertEqual(room['capacity_persons'], 6)
        self.assertEqual(room['bedrooms_count'], 2)
        self.assertEqual(room['highlights'], ['Piscine privée', 'Vue panoramique'])
        self.assertEqual(room['from_price'], '450000.00')

    def test_room_detail_by_slug_and_uuid_both_work(self):
        for ref in ('villa-hibiscus', str(self.villa.id)):
            response = self.client.get(
                f'/api/v1/hotel/public/hotels/{self.hotel.id}/rooms/{ref}/',
            )
            self.assertEqual(response.status_code, 200, response.content)
            self.assertEqual(response.data['room']['display_name'], 'Villa Hibiscus')
            self.assertEqual(len(response.data['services']), 1)

    def test_calendar_marks_booked_dates(self):
        ci = date.today() + timedelta(days=3)
        co = ci + timedelta(days=2)
        guest_resp = self.client.post(
            f'/api/v1/hotel/public/hotels/{self.hotel.id}/book/',
            {
                'room_type': str(self.villa_type.id),
                'room': str(self.villa.id),
                'check_in_date': str(ci),
                'check_out_date': str(co),
                'first_name': 'Alice',
                'last_name': 'Guest',
                'email': 'alice@guest.test',
                'adults': 2,
            },
            format='json',
        )
        self.assertEqual(guest_resp.status_code, 201, guest_resp.content)

        response = self.client.get(
            f'/api/v1/hotel/public/hotels/{self.hotel.id}/rooms/villa-hibiscus/calendar/?months=2',
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(len(response.data['months']), 2)
        booked = response.data['booked_dates']
        self.assertIn(ci.isoformat(), booked)
        self.assertIn((ci + timedelta(days=1)).isoformat(), booked)
        self.assertNotIn(co.isoformat(), booked)

    def test_booking_with_extras_includes_them_in_total(self):
        ci = date.today() + timedelta(days=10)
        co = ci + timedelta(days=2)  # 2 nuits x 450000 = 900000
        response = self.client.post(
            f'/api/v1/hotel/public/hotels/{self.hotel.id}/book/',
            {
                'room_type': str(self.villa_type.id),
                'room': str(self.villa.id),
                'check_in_date': str(ci),
                'check_out_date': str(co),
                'first_name': 'Bob',
                'last_name': 'Guest',
                'email': 'bob@guest.test',
                'adults': 2,
                'extras': [{'id': str(self.breakfast.id), 'quantity': 4}],
            },
            format='json',
        )
        self.assertEqual(response.status_code, 201, response.content)
        # 900000 + 4 x 25000 = 1 000 000
        self.assertEqual(response.data['extras_total'], '100000.00')
        reservation = Reservation.objects.get(reference=response.data['reference'])
        self.assertEqual(reservation.total_amount, Decimal('1000000.00'))
        self.assertEqual(reservation.extras[0]['name'], 'Petit-déjeuner renforcé')
        self.assertEqual(reservation.extras[0]['quantity'], 4)

    def test_booking_rejects_unknown_extra(self):
        ci = date.today() + timedelta(days=20)
        co = ci + timedelta(days=1)
        response = self.client.post(
            f'/api/v1/hotel/public/hotels/{self.hotel.id}/book/',
            {
                'room_type': str(self.villa_type.id),
                'check_in_date': str(ci),
                'check_out_date': str(co),
                'first_name': 'Eve',
                'last_name': 'Guest',
                'email': 'eve@guest.test',
                'adults': 1,
                'extras': [{'id': '00000000-0000-0000-0000-000000000000', 'quantity': 1}],
            },
            format='json',
        )
        self.assertEqual(response.status_code, 400, response.content)
