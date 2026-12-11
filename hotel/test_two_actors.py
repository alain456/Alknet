"""Hôtel : deux acteurs seulement — Manager et Réceptionniste."""
from django.contrib.auth import get_user_model
from django.test import TestCase

from businesses.models import Business, BusinessCategory, BusinessEmployee, BusinessRole
from hotel.role_defaults import HOTEL_DEFAULT_ROLES, seed_hotel_default_roles

from .models import HotelProfile

User = get_user_model()


class TwoHotelActorsTests(TestCase):
    def setUp(self):
        cat = BusinessCategory.objects.create(name='Hôtel', slug='hotel-two-actors')
        self.owner = User.objects.create_user(
            email='owner-actors@hotel.test', password='pass', role='BUSINESS_OWNER',
        )
        self.hotel = Business.objects.create(
            owner=self.owner, primary_category=cat, category=cat,
            name='Hôtel Deux Acteurs', email='actors@hotel.test',
            is_active=True, is_verified=True,
        )
        HotelProfile.objects.get_or_create(
            business=self.hotel,
            defaults={'trade_name': 'Hôtel Deux Acteurs', 'status': 'ACTIVE'},
        )

    def _employee_with_role(self, email, role_name, level='STAFF_ACCESS'):
        user = User.objects.create_user(email=email, password='pass', role='CUSTOMER')
        role = BusinessRole.objects.create(
            business=self.hotel, name=role_name,
            system_access_level=level, permissions=[],
        )
        employee = BusinessEmployee.objects.create(
            user=user, business=self.hotel, role=role, position='', is_active=True,
        )
        return employee

    def test_catalog_has_only_manager_and_receptionist(self):
        self.assertEqual(
            [spec['name'] for spec in HOTEL_DEFAULT_ROLES],
            ['Manager', 'Réceptionniste'],
        )
        manager_perms = HOTEL_DEFAULT_ROLES[0]['permissions']
        self.assertIn('hotel.manage', manager_perms)
        self.assertIn('hotel.roles.delete', manager_perms)
        self.assertIn('hotel.cashier.create', manager_perms)

        receptionist_perms = HOTEL_DEFAULT_ROLES[1]['permissions']
        for code in (
            'hotel.stays.check_in', 'hotel.stays.check_out',
            'hotel.reservations.reply', 'hotel.reservations.confirm',
            'hotel.housekeeping.assign', 'hotel.cashier.create',
            'hotel.maintenance.create',
        ):
            self.assertIn(code, receptionist_perms)
        for code in ('hotel.rooms.delete', 'hotel.roles.create', 'hotel.rates.update'):
            self.assertNotIn(code, receptionist_perms)

    def test_seed_converges_existing_actors_to_two_roles(self):
        owner_emp = self._employee_with_role(
            'old-owner@hotel.test', 'Propriétaire', level='OWNER_ACCESS',
        )
        cashier_emp = self._employee_with_role('old-cashier@hotel.test', 'Caissier')
        custom_emp = self._employee_with_role('old-concierge@hotel.test', 'Concierge')

        seed_hotel_default_roles(self.hotel)

        names = set(BusinessRole.objects.filter(business=self.hotel).values_list('name', flat=True))
        self.assertEqual(names, {'Manager', 'Réceptionniste'})

        owner_emp.refresh_from_db()
        self.assertEqual(owner_emp.role.name, 'Manager')
        cashier_emp.refresh_from_db()
        self.assertEqual(cashier_emp.role.name, 'Réceptionniste')
        custom_emp.refresh_from_db()
        self.assertEqual(custom_emp.role.name, 'Réceptionniste')

        # Idempotent : un second passage ne crée ni ne supprime rien d'autre.
        created, _roles = seed_hotel_default_roles(self.hotel)
        self.assertEqual(created, 0)
        self.assertEqual(
            BusinessRole.objects.filter(business=self.hotel).count(), 2,
        )
