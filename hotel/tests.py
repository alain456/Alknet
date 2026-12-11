"""Circuit opérationnel : check-out → gouvernante → agent → inspection → Prête
(+ signalement → maintenance → retour ménage)."""
from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core import mail
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from business_categories.models import BusinessCategory
from businesses.models import Business, BusinessEmployee, BusinessRole
from hotel.models import Guest, HotelProfile, HousekeepingTask, MaintenanceTicket, RatePlan, Reservation, Room, RoomType
from hotel.role_defaults import HOTEL_DEFAULT_ROLES
from hotel.services import check_in_reservation, check_out_stay

User = get_user_model()


_LEGACY_ACTOR_MAP = {
    'Propriétaire': 'Manager',
    'Manager hôtel': 'Manager',
    'Agent réservations': 'Réceptionniste',
    'Gouvernante': 'Réceptionniste',
    'Agent de ménage': 'Réceptionniste',
    'Caissier': 'Réceptionniste',
    'Maintenance': 'Réceptionniste',
}


def _role_perms(name):
    name = _LEGACY_ACTOR_MAP.get(name, name)
    for spec in HOTEL_DEFAULT_ROLES:
        if spec['name'] == name:
            return list(spec['permissions']), spec['system_access_level']
    raise KeyError(name)


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class HotelHousekeepingCircuitTests(TestCase):
    def setUp(self):
        cat = BusinessCategory.objects.create(name='Hôtel', slug='hotel-hk-circuit')
        self.owner = User.objects.create_user(
            email='owner@hotel.test', password='pass', role='BUSINESS_OWNER',
            first_name='Owner',
        )
        self.hotel = Business.objects.create(
            owner=self.owner,
            primary_category=cat,
            category=cat,
            name='Hôtel Circuit',
            email='hotel@test.bi',
        )
        HotelProfile.objects.get_or_create(business=self.hotel, defaults={'trade_name': 'Hôtel Circuit'})

        self.gouvernante = self._staff('gov@hotel.test', 'Gouvernante', 'Gouvernante')
        self.agent = self._staff('agent@hotel.test', 'Agent de ménage', 'Agent ménage')
        self.maint = self._staff('maint@hotel.test', 'Maintenance', 'Technicien')
        self.reception = self._staff('front@hotel.test', 'Réceptionniste', 'Réception')

        self.room_type = RoomType.objects.create(
            hotel=self.hotel, name='Standard', base_price=Decimal('50000'),
        )
        self.room = Room.objects.create(
            hotel=self.hotel,
            room_type=self.room_type,
            number='101',
            operational_status='AVAILABLE',
            housekeeping_status='READY',
        )
        self.guest = Guest.objects.create(
            hotel=self.hotel, first_name='Client', last_name='Test', email='guest@test.bi',
        )

        self.client = APIClient()

    def _staff(self, email, role_name, position):
        user = User.objects.create_user(
            email=email, password='pass', role='CUSTOMER', first_name=role_name.split()[0],
        )
        perms, level = _role_perms(role_name)
        role = BusinessRole.objects.create(
            business=self.hotel,
            name=role_name,
            system_access_level=level,
            permissions=perms,
        )
        BusinessEmployee.objects.create(
            user=user, business=self.hotel, role=role, position=position, is_active=True,
        )
        return user

    def _in_house_stay(self):
        today = date.today()
        res = Reservation.objects.create(
            hotel=self.hotel,
            guest=self.guest,
            room_type=self.room_type,
            room=self.room,
            check_in_date=today,
            check_out_date=today + timedelta(days=1),
            adults=1,
            amount_per_night=Decimal('50000'),
            total_amount=Decimal('50000'),
            status='CONFIRMED',
            payment_status='PAID',
            reference=f'RES-TEST-{User.objects.count():06d}',
        )
        stay = check_in_reservation(res, self.room, self.reception)
        stay.folio.refresh_from_db()
        deposit = stay.folio.payments.get()
        self.assertEqual(deposit.method, 'BURUNDIPAY')
        self.assertEqual(deposit.notes, 'Acompte réservation')
        self.assertEqual(stay.folio.balance, Decimal('0'))
        self.assertEqual(stay.folio.paid_amount, Decimal('50000'))
        return stay

    def test_full_circuit_checkout_to_ready(self):
        stay = self._in_house_stay()
        mail.outbox.clear()

        inv = check_out_stay(stay, self.reception)
        self.room.refresh_from_db()
        task = HousekeepingTask.objects.filter(hotel=self.hotel, room=self.room).latest('created_at')

        self.assertEqual(self.room.operational_status, 'CLEANING')
        self.assertEqual(self.room.housekeeping_status, 'CLEANING_REQUIRED')
        self.assertEqual(task.status, 'PENDING')
        self.assertEqual(task.priority, 'HIGH')
        self.assertTrue(hasattr(inv, '_hk_notification'))
        self.assertTrue(inv._hk_notification.get('ok') or inv._hk_notification.get('in_app'))
        # Email gouvernante
        gov_mails = [m for m in mail.outbox if self.gouvernante.email in m.to]
        self.assertTrue(gov_mails, 'La gouvernante doit recevoir un email CLEANING_REQUIRED')

        # Gouvernante assigne l'agent
        self.client.force_authenticate(self.gouvernante)
        r = self.client.post(
            f'/api/v1/hotel/housekeeping/{task.id}/assign/',
            {'assigned_to': str(self.agent.id)},
            format='json',
        )
        self.assertEqual(r.status_code, 200, r.content)
        task.refresh_from_db()
        self.assertEqual(task.status, 'ASSIGNED')
        self.assertEqual(task.assigned_to_id, self.agent.id)

        # Agent démarre puis termine → INSPECTION
        self.client.force_authenticate(self.agent)
        r = self.client.post(f'/api/v1/hotel/housekeeping/{task.id}/start/', {}, format='json')
        self.assertEqual(r.status_code, 200, r.content)
        r = self.client.post(
            f'/api/v1/hotel/housekeeping/{task.id}/complete/',
            {'mark_ready': False},
            format='json',
        )
        self.assertEqual(r.status_code, 200, r.content)
        self.room.refresh_from_db()
        self.assertEqual(self.room.housekeeping_status, 'INSPECTION')
        self.assertEqual(self.room.operational_status, 'CLEANING')

        # Chambre pas encore revendable pour arrivée aujourd'hui
        from hotel.services import available_rooms
        free = available_rooms(self.hotel, self.room_type.id, date.today(), date.today() + timedelta(days=1))
        self.assertNotIn(self.room, free)

        # Gouvernante valide Prête
        self.client.force_authenticate(self.gouvernante)
        r = self.client.post(f'/api/v1/hotel/rooms/{self.room.id}/mark-ready/', {}, format='json')
        self.assertEqual(r.status_code, 200, r.content)
        self.room.refresh_from_db()
        self.assertEqual(self.room.housekeeping_status, 'READY')
        self.assertEqual(self.room.operational_status, 'AVAILABLE')

        free = available_rooms(self.hotel, self.room_type.id, date.today(), date.today() + timedelta(days=1))
        self.assertIn(self.room, free)

    def test_agent_signals_maintenance_then_returns_to_hk(self):
        stay = self._in_house_stay()
        check_out_stay(stay, self.reception)
        task = HousekeepingTask.objects.filter(hotel=self.hotel, room=self.room).latest('created_at')

        self.client.force_authenticate(self.gouvernante)
        self.client.post(
            f'/api/v1/hotel/housekeeping/{task.id}/assign/',
            {'assigned_to': str(self.agent.id)},
            format='json',
        )

        self.client.force_authenticate(self.agent)
        self.client.post(f'/api/v1/hotel/housekeeping/{task.id}/start/', {}, format='json')
        r = self.client.post(
            f'/api/v1/hotel/housekeeping/{task.id}/report-issue/',
            {
                'description': 'Robinet cassé',
                'blocks_room': True,
                'priority': 'HIGH',
            },
            format='json',
        )
        self.assertEqual(r.status_code, 201, r.content)
        ticket = MaintenanceTicket.objects.get(id=r.data['id'])
        self.assertEqual(ticket.category, 'HOUSEKEEPING')
        self.assertEqual(ticket.opened_by_id, self.agent.id)
        self.room.refresh_from_db()
        self.assertEqual(self.room.operational_status, 'MAINTENANCE')

        # Maintenance résout → nouvelle tâche ménage + notif gouvernante
        mail.outbox.clear()
        self.client.force_authenticate(self.maint)
        r = self.client.post(f'/api/v1/hotel/maintenance/{ticket.id}/resolve/', {}, format='json')
        self.assertEqual(r.status_code, 200, r.content)
        self.room.refresh_from_db()
        self.assertEqual(self.room.housekeeping_status, 'CLEANING_REQUIRED')
        follow = HousekeepingTask.objects.filter(
            hotel=self.hotel, room=self.room, comment__icontains='maintenance',
        ).exclude(pk=task.pk)
        self.assertTrue(follow.exists(), 'Après maintenance, une tâche ménage doit être créée')
        gov_mails = [m for m in mail.outbox if self.gouvernante.email in m.to]
        self.assertTrue(gov_mails, 'La gouvernante doit être notifiée après résolution maintenance')

    def test_outsider_cannot_assign_or_mark_ready(self):
        stay = self._in_house_stay()
        check_out_stay(stay, self.reception)
        task = HousekeepingTask.objects.filter(hotel=self.hotel, room=self.room).latest('created_at')

        outsider = User.objects.create_user(
            email='outsider@hotel.test', password='pass', role='CUSTOMER',
        )
        self.client.force_authenticate(outsider)
        r = self.client.post(
            f'/api/v1/hotel/housekeeping/{task.id}/assign/',
            {'assigned_to': str(self.agent.id)},
            format='json',
        )
        self.assertIn(r.status_code, (403, 401, 404))

        r = self.client.post(f'/api/v1/hotel/rooms/{self.room.id}/mark-ready/', {}, format='json')
        self.assertIn(r.status_code, (403, 404))

    def test_resolve_rate_plan_auto_creates_from_base_price(self):
        from hotel.models import RatePlan
        from hotel.rate_resolution import resolve_rate_plan

        bare = RoomType.objects.create(
            hotel=self.hotel, name='Suite Auto', base_price=Decimal('75000'),
        )
        self.assertFalse(RatePlan.objects.filter(room_type=bare).exists())
        mail.outbox.clear()
        rate, meta = resolve_rate_plan(self.hotel, bare, auto_create=True, notify=True)
        self.assertIsNotNone(rate)
        self.assertTrue(meta.get('created'))
        self.assertEqual(rate.price_per_night, Decimal('75000'))
        self.assertTrue(RatePlan.objects.filter(room_type=bare, is_active=True).exists())
        # Ops notified (owner at minimum)
        self.assertTrue(any(self.owner.email in m.to for m in mail.outbox) or meta.get('notified'))


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class HotelReservationReplyTests(TestCase):
    def setUp(self):
        cat = BusinessCategory.objects.create(name='Hôtel', slug='hotel-reply')
        self.owner = User.objects.create_user(
            email='owner-reply@hotel.test', password='pass', role='BUSINESS_OWNER',
        )
        self.hotel = Business.objects.create(
            owner=self.owner,
            primary_category=cat,
            category=cat,
            name='Hôtel Reply',
            email='hotel-reply@test.bi',
        )
        HotelProfile.objects.get_or_create(business=self.hotel, defaults={'trade_name': 'Hôtel Reply'})
        self.agent = self._staff('agent-res@hotel.test', 'Réceptionniste', 'Agent résa')
        self.hk = self._staff('hk-reply@hotel.test', 'Agent de ménage', 'HK')
        self.room_type = RoomType.objects.create(
            hotel=self.hotel, name='Standard', base_price=Decimal('40000'),
        )
        self.guest_user = User.objects.create_user(
            email='client-reply@test.bi', password='pass', role='CUSTOMER', first_name='Alice',
        )
        self.guest = Guest.objects.create(
            hotel=self.hotel,
            user=self.guest_user,
            first_name='Alice',
            last_name='Client',
            email='client-reply@test.bi',
        )
        today = date.today()
        self.reservation = Reservation.objects.create(
            hotel=self.hotel,
            guest=self.guest,
            room_type=self.room_type,
            check_in_date=today + timedelta(days=2),
            check_out_date=today + timedelta(days=4),
            adults=1,
            amount_per_night=Decimal('40000'),
            total_amount=Decimal('80000'),
            status='PENDING',
            payment_status='UNPAID',
            special_requests='[2026-03-18 10:00 — Alice] Besoin d’un lit bébé',
            reference='RES-REPLY-0001',
        )
        self.client = APIClient()

    def _staff(self, email, role_name, position):
        user = User.objects.create_user(
            email=email, password='pass', role='CUSTOMER', first_name=role_name.split()[0],
        )
        perms, level = _role_perms(role_name)
        role = BusinessRole.objects.create(
            business=self.hotel,
            name=role_name,
            system_access_level=level,
            permissions=perms,
        )
        BusinessEmployee.objects.create(
            user=user, business=self.hotel, role=role, position=position, is_active=True,
        )
        return user

    def test_agent_can_reply_visible_in_special_requests(self):
        mail.outbox.clear()
        self.client.force_authenticate(self.agent)
        r = self.client.post(
            f'/api/v1/hotel/reservations/{self.reservation.id}/reply/',
            {'message': 'Lit bébé confirmé pour votre arrivée.'},
            format='json',
        )
        self.assertEqual(r.status_code, 200, r.content)
        self.reservation.refresh_from_db()
        self.assertIn('Lit bébé confirmé', self.reservation.special_requests)
        self.assertIn('Hôtel Reply', self.reservation.special_requests)
        self.assertTrue(any(self.guest.email in m.to for m in mail.outbox))

    def test_outsider_cannot_reply_without_permission(self):
        outsider = User.objects.create_user(
            email='outsider-reply@hotel.test', password='pass', role='CUSTOMER',
        )
        self.client.force_authenticate(outsider)
        r = self.client.post(
            f'/api/v1/hotel/reservations/{self.reservation.id}/reply/',
            {'message': 'Non autorisé'},
            format='json',
        )
        self.assertIn(r.status_code, (403, 404))

    def test_reply_permission_in_agent_defaults(self):
        from hotel.permission_catalog import expand_hotel_permissions
        perms, _ = _role_perms('Réceptionniste')
        eff = expand_hotel_permissions(perms)
        self.assertIn('hotel.reservations.reply', eff)

    def test_client_message_helpers(self):
        from hotel.client_messages import client_message_pending, has_client_message
        thread = (
            '[2026-03-18 10:00 — Alice] Besoin d’un lit bébé\n'
            '[2026-03-18 10:05 — Hôtel Reply · Agent] Confirmé'
        )
        self.assertTrue(has_client_message(thread))
        self.assertFalse(client_message_pending(thread))
        pending = thread + '\n[2026-03-18 11:00 — Alice] Merci, et un berceau ?'
        self.assertTrue(client_message_pending(pending))
        self.assertFalse(has_client_message('Vue mer svp'))


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class HotelDepartureReminderTests(TestCase):
    def setUp(self):
        cat = BusinessCategory.objects.create(name='Hôtel', slug='hotel-depart')
        self.owner = User.objects.create_user(
            email='owner-dep@hotel.test', password='pass', role='BUSINESS_OWNER',
        )
        self.hotel = Business.objects.create(
            owner=self.owner,
            primary_category=cat,
            category=cat,
            name='Hôtel Départ',
            email='hotel-dep@test.bi',
        )
        HotelProfile.objects.get_or_create(business=self.hotel, defaults={'trade_name': 'Hôtel Départ'})
        perms, level = _role_perms('Réceptionniste')
        role = BusinessRole.objects.create(
            business=self.hotel, name='Réceptionniste',
            system_access_level=level, permissions=perms,
        )
        self.agent = User.objects.create_user(
            email='agent-dep@hotel.test', password='pass', role='CUSTOMER', first_name='Agent',
        )
        BusinessEmployee.objects.create(
            user=self.agent, business=self.hotel, role=role, position='Agent', is_active=True,
        )
        self.guest_user = User.objects.create_user(
            email='guest-dep@test.bi', password='pass', role='CUSTOMER', first_name='Bob',
        )
        self.guest = Guest.objects.create(
            hotel=self.hotel, user=self.guest_user,
            first_name='Bob', last_name='Client', email='guest-dep@test.bi',
        )
        self.room_type = RoomType.objects.create(
            hotel=self.hotel, name='Standard', base_price=Decimal('30000'),
        )
        today = date.today()
        self.reservation = Reservation.objects.create(
            hotel=self.hotel,
            guest=self.guest,
            room_type=self.room_type,
            check_in_date=today - timedelta(days=1),
            check_out_date=today + timedelta(days=1),
            adults=1,
            amount_per_night=Decimal('30000'),
            total_amount=Decimal('60000'),
            status='CHECKED_IN',
            payment_status='PAID',
            reference='RES-DEP-0001',
        )

    def test_process_sends_staff_and_client_once(self):
        from hotel.departure_reminders import process_departure_reminders
        mail.outbox.clear()
        r1 = process_departure_reminders(hotel=self.hotel)
        self.assertEqual(r1['sent'], 1)
        self.reservation.refresh_from_db()
        self.assertIsNotNone(self.reservation.departure_reminder_sent_at)
        self.assertIn('termine demain', self.reservation.departure_reminder_note.lower().replace('é', 'e'))
        recipients = {addr for m in mail.outbox for addr in m.to}
        self.assertIn(self.guest.email, recipients)
        self.assertTrue(self.owner.email in recipients or self.agent.email in recipients)
        mail.outbox.clear()
        r2 = process_departure_reminders(hotel=self.hotel)
        self.assertEqual(r2['sent'], 0)
        self.assertEqual(len(mail.outbox), 0)


@override_settings(
    EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
    BURUNDIPAY_STUB=True,
    DEBUG=True,
)
class HotelCashierTests(TestCase):
    def setUp(self):
        cat = BusinessCategory.objects.create(name='Hôtel', slug='hotel-cashier')
        self.owner = User.objects.create_user(
            email='owner-cash@hotel.test', password='pass', role='BUSINESS_OWNER',
        )
        self.hotel = Business.objects.create(
            owner=self.owner,
            primary_category=cat,
            category=cat,
            name='Hôtel Caisse',
            email='hotel-cash@test.bi',
        )
        HotelProfile.objects.get_or_create(business=self.hotel, defaults={'trade_name': 'Hôtel Caisse'})
        self.cashier = self._staff('caissier@hotel.test', 'Caissier', 'Caissier')
        self.reception = self._staff('front-cash@hotel.test', 'Réceptionniste', 'Réception')
        self.room_type = RoomType.objects.create(
            hotel=self.hotel, name='Standard', base_price=Decimal('60000'),
        )
        self.room = Room.objects.create(
            hotel=self.hotel,
            room_type=self.room_type,
            number='201',
            operational_status='AVAILABLE',
            housekeeping_status='READY',
        )
        self.guest = Guest.objects.create(
            hotel=self.hotel, first_name='Jean', last_name='Payeur', email='jean@test.bi', phone='79123456',
        )
        self.client = APIClient()

    def _staff(self, email, role_name, position):
        user = User.objects.create_user(
            email=email, password='pass', role='CUSTOMER', first_name=role_name.split()[0],
        )
        perms, level = _role_perms(role_name)
        role = BusinessRole.objects.create(
            business=self.hotel,
            name=role_name,
            system_access_level=level,
            permissions=perms,
        )
        BusinessEmployee.objects.create(
            user=user, business=self.hotel, role=role, position=position, is_active=True,
        )
        return user

    def _open_folio(self):
        today = date.today()
        res = Reservation.objects.create(
            hotel=self.hotel,
            guest=self.guest,
            room_type=self.room_type,
            room=self.room,
            check_in_date=today,
            check_out_date=today + timedelta(days=1),
            adults=1,
            amount_per_night=Decimal('60000'),
            total_amount=Decimal('60000'),
            status='CONFIRMED',
            payment_status='UNPAID',
            reference=f'RES-CASH-{User.objects.count():06d}',
        )
        stay = check_in_reservation(res, self.room, self.reception)
        stay.folio.recalculate()
        return stay.folio

    def test_cash_payment_returns_receipt(self):
        folio = self._open_folio()
        self.client.force_authenticate(self.cashier)
        r = self.client.post(
            '/api/v1/hotel/payments/',
            {'folio': str(folio.id), 'amount': '15000', 'method': 'CASH'},
            format='json',
        )
        self.assertEqual(r.status_code, 201, r.content)
        self.assertIn('receipt', r.data)
        self.assertTrue(r.data['receipt']['receipt_number'].startswith('REC-'))
        self.assertEqual(r.data['receipt']['payment']['method'], 'CASH')
        self.assertEqual(r.data['receipt']['guest']['name'].strip(), 'Jean Payeur')

        rid = r.data['id']
        r2 = self.client.get(f'/api/v1/hotel/payments/{rid}/receipt/')
        self.assertEqual(r2.status_code, 200, r2.content)
        self.assertEqual(r2.data['receipt_number'], r.data['receipt']['receipt_number'])

    def test_cash_close_blocks_further_payments(self):
        folio = self._open_folio()
        self.client.force_authenticate(self.cashier)
        r = self.client.post(
            '/api/v1/hotel/payments/',
            {'folio': str(folio.id), 'amount': '10000', 'method': 'CASH'},
            format='json',
        )
        self.assertEqual(r.status_code, 201, r.content)

        close = self.client.post(
            '/api/v1/hotel/cash-closings/',
            {'period_date': str(date.today())},
            format='json',
        )
        self.assertEqual(close.status_code, 201, close.content)
        self.assertTrue(close.data.get('is_locked'))

        dash = self.client.get('/api/v1/hotel/cashier-dashboard/')
        self.assertEqual(dash.status_code, 200, dash.content)
        self.assertTrue(dash.data['cash_closed_today'])

        blocked = self.client.post(
            '/api/v1/hotel/payments/',
            {'folio': str(folio.id), 'amount': '5000', 'method': 'CASH'},
            format='json',
        )
        self.assertEqual(blocked.status_code, 400, blocked.content)

    def test_folio_burundipay_stub_flow(self):
        folio = self._open_folio()
        self.client.force_authenticate(self.cashier)
        init = self.client.post(
            f'/api/v1/hotel/folios/{folio.id}/pay-burundipay/',
            {'amount': '20000', 'payer_phone': '79123456'},
            format='json',
        )
        self.assertEqual(init.status_code, 200, init.content)
        self.assertTrue(init.data['ok'])
        self.assertEqual(init.data['payment']['status'], 'AWAITING_PIN')
        payment_id = init.data['payment']['id']

        confirm = self.client.post(
            f'/api/v1/hotel/folios/{folio.id}/confirm-burundipay/',
            {'payment_id': payment_id},
            format='json',
        )
        self.assertEqual(confirm.status_code, 200, confirm.content)
        self.assertTrue(confirm.data['ok'])
        self.assertEqual(confirm.data['payment']['status'], 'PAID')

        folio.refresh_from_db()
        self.assertEqual(folio.paid_amount, Decimal('20000.00'))


class HotelPublicBookAndTenantTests(TestCase):
    def setUp(self):
        cat = BusinessCategory.objects.create(name='Hôtel', slug='hotel-public-book')
        self.owner = User.objects.create_user(
            email='owner-pub@hotel.test', password='pass', role='BUSINESS_OWNER',
        )
        self.other_owner = User.objects.create_user(
            email='other-pub@hotel.test', password='pass', role='BUSINESS_OWNER',
        )
        self.hotel = Business.objects.create(
            owner=self.owner,
            primary_category=cat,
            category=cat,
            name='Hôtel Public',
            email='pub@hotel.test',
            is_active=True,
            is_verified=True,
        )
        HotelProfile.objects.get_or_create(
            business=self.hotel,
            defaults={'trade_name': 'Hôtel Public', 'status': 'ACTIVE'},
        )
        self.other = Business.objects.create(
            owner=self.other_owner,
            primary_category=cat,
            category=cat,
            name='Autre Hôtel',
            email='other@hotel.test',
            is_active=True,
            is_verified=True,
        )
        HotelProfile.objects.get_or_create(
            business=self.other,
            defaults={'trade_name': 'Autre', 'status': 'ACTIVE'},
        )
        self.room_type = RoomType.objects.create(
            hotel=self.hotel, name='Double', base_price=Decimal('80000'),
            capacity_adults=2, capacity_children=1,
        )
        self.room = Room.objects.create(
            hotel=self.hotel,
            room_type=self.room_type,
            number='201',
            operational_status='AVAILABLE',
            housekeeping_status='READY',
        )
        self.client = APIClient()

    def test_public_book_creates_pending(self):
        ci = date.today() + timedelta(days=2)
        co = ci + timedelta(days=2)
        r = self.client.post(
            f'/api/v1/hotel/public/hotels/{self.hotel.id}/book/',
            {
                'room_type': str(self.room_type.id),
                'room': str(self.room.id),
                'check_in_date': str(ci),
                'check_out_date': str(co),
                'first_name': 'Alice',
                'last_name': 'Guest',
                'email': 'alice@guest.test',
                'phone': '79000001',
                'adults': 1,
                'children': 0,
            },
            format='json',
        )
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(r.data.get('status') or r.data.get('reservation', {}).get('status'), 'PENDING')
        reservation = Reservation.objects.get(reference=r.data['reference'])
        self.assertEqual(reservation.room_id, self.room.id)

    def test_public_book_rejects_past_check_in(self):
        ci = date.today() - timedelta(days=1)
        co = ci + timedelta(days=2)
        r = self.client.post(
            f'/api/v1/hotel/public/hotels/{self.hotel.id}/book/',
            {
                'room_type': str(self.room_type.id),
                'room': str(self.room.id),
                'check_in_date': str(ci),
                'check_out_date': str(co),
                'first_name': 'Past',
                'last_name': 'Guest',
                'email': 'past@guest.test',
                'adults': 1,
            },
            format='json',
        )
        self.assertEqual(r.status_code, 400, r.content)
        self.assertFalse(Reservation.objects.filter(hotel=self.hotel).exists())

    def test_public_book_rejects_below_rate_min_nights(self):
        rate = RatePlan.objects.create(
            hotel=self.hotel, room_type=self.room_type, name='Week-end',
            price_per_night=Decimal('80000'), min_nights=3, is_active=True,
        )
        ci = date.today() + timedelta(days=7)
        co = ci + timedelta(days=1)
        r = self.client.post(
            f'/api/v1/hotel/public/hotels/{self.hotel.id}/book/',
            {
                'room_type': str(self.room_type.id),
                'room': str(self.room.id),
                'rate_plan': str(rate.id),
                'check_in_date': str(ci),
                'check_out_date': str(co),
                'first_name': 'Short',
                'last_name': 'Stay',
                'email': 'short@guest.test',
                'adults': 1,
            },
            format='json',
        )
        self.assertEqual(r.status_code, 400, r.content)
        self.assertFalse(Reservation.objects.filter(hotel=self.hotel).exists())

    def test_public_book_rejects_invalid_adults(self):
        ci = date.today() + timedelta(days=7)
        co = ci + timedelta(days=1)
        r = self.client.post(
            f'/api/v1/hotel/public/hotels/{self.hotel.id}/book/',
            {
                'room_type': str(self.room_type.id),
                'room': str(self.room.id),
                'check_in_date': str(ci),
                'check_out_date': str(co),
                'first_name': 'Bad',
                'last_name': 'Count',
                'email': 'bad@guest.test',
                'adults': 'deux',
            },
            format='json',
        )
        self.assertEqual(r.status_code, 400, r.content)
        self.assertFalse(Reservation.objects.filter(hotel=self.hotel).exists())

    def test_public_book_requires_guest_email(self):
        ci = date.today() + timedelta(days=9)
        co = ci + timedelta(days=1)
        r = self.client.post(
            f'/api/v1/hotel/public/hotels/{self.hotel.id}/book/',
            {
                'room_type': str(self.room_type.id),
                'room': str(self.room.id),
                'check_in_date': str(ci),
                'check_out_date': str(co),
                'first_name': 'No',
                'last_name': 'Mail',
                'adults': 1,
            },
            format='json',
        )
        self.assertEqual(r.status_code, 400, r.content)
        self.assertFalse(Reservation.objects.filter(hotel=self.hotel).exists())

    def test_public_book_reuses_existing_guest(self):
        def book(ci_offset, email):
            ci = date.today() + timedelta(days=ci_offset)
            co = ci + timedelta(days=1)
            return self.client.post(
                f'/api/v1/hotel/public/hotels/{self.hotel.id}/book/',
                {
                    'room_type': str(self.room_type.id),
                    'room': str(self.room.id),
                    'check_in_date': str(ci),
                    'check_out_date': str(co),
                    'first_name': 'Repeat',
                    'last_name': 'Guest',
                    'email': email,
                    'phone': '79000002',
                    'adults': 1,
                },
                format='json',
            )

        r1 = book(30, 'repeat@guest.test')
        self.assertEqual(r1.status_code, 201, r1.content)
        r2 = book(40, 'repeat@guest.test')
        self.assertEqual(r2.status_code, 201, r2.content)
        self.assertEqual(
            Guest.objects.filter(hotel=self.hotel, email='repeat@guest.test').count(), 1,
        )
        res1 = Reservation.objects.get(reference=r1.data['reference'])
        res2 = Reservation.objects.get(reference=r2.data['reference'])
        self.assertEqual(res1.guest_id, res2.guest_id)

    def test_available_rooms_future_includes_currently_occupied(self):
        from hotel.services import available_rooms
        self.room.operational_status = 'OCCUPIED'
        self.room.housekeeping_status = 'READY'
        self.room.save(update_fields=['operational_status', 'housekeeping_status'])

        future_ci = date.today() + timedelta(days=3)
        future = available_rooms(self.hotel, self.room_type.id, future_ci, future_ci + timedelta(days=1))
        self.assertIn(self.room, list(future))

        today = date.today()
        immediate = available_rooms(self.hotel, self.room_type.id, today, today + timedelta(days=1))
        self.assertNotIn(self.room, list(immediate))

    def test_expire_unpaid_pending_reservations(self):
        from hotel.tasks import expire_unpaid_pending_reservations

        ci = date.today() + timedelta(days=14)
        co = ci + timedelta(days=2)
        r = self.client.post(
            f'/api/v1/hotel/public/hotels/{self.hotel.id}/book/',
            {
                'room_type': str(self.room_type.id),
                'room': str(self.room.id),
                'check_in_date': str(ci),
                'check_out_date': str(co),
                'first_name': 'Old',
                'last_name': 'Unpaid',
                'email': 'old@guest.test',
                'adults': 1,
            },
            format='json',
        )
        self.assertEqual(r.status_code, 201, r.content)
        res = Reservation.objects.get(reference=r.data['reference'])
        self.assertEqual(res.status, 'PENDING')
        self.assertEqual(res.payment_status, 'UNPAID')

        # Récente : pas expirée. Vieillie au-delà du délai : expirée.
        expire_unpaid_pending_reservations()
        res.refresh_from_db()
        self.assertEqual(res.status, 'PENDING')
        Reservation.objects.filter(pk=res.pk).update(
            created_at=timezone.now() - timedelta(hours=25),
        )
        expire_unpaid_pending_reservations()
        res.refresh_from_db()
        self.assertEqual(res.status, 'EXPIRED')

        # Le paiement d'une réservation expirée est refusé.
        pay = self.client.post(
            f'/api/v1/hotel/public/reservations/{res.id}/pay/',
            {'payer_phone': '79000001', 'payment_token': res.payment_token},
            format='json',
        )
        self.assertEqual(pay.status_code, 400, pay.content)
        res.refresh_from_db()
        self.assertNotEqual(res.payment_status, 'PAID')

        # La chambre est libérée pour les mêmes dates.
        r2 = self.client.post(
            f'/api/v1/hotel/public/hotels/{self.hotel.id}/book/',
            {
                'room_type': str(self.room_type.id),
                'room': str(self.room.id),
                'check_in_date': str(ci),
                'check_out_date': str(co),
                'first_name': 'New',
                'last_name': 'Guest',
                'email': 'new@guest.test',
                'adults': 1,
            },
            format='json',
        )
        self.assertEqual(r2.status_code, 201, r2.content)

    def test_public_book_throttled(self):
        from unittest.mock import patch

        from django.core.cache import cache

        from config.throttling import HotelBookingThrottle

        cache.clear()

        def book(ci_offset, email):
            ci = date.today() + timedelta(days=ci_offset)
            co = ci + timedelta(days=1)
            return self.client.post(
                f'/api/v1/hotel/public/hotels/{self.hotel.id}/book/',
                {
                    'room_type': str(self.room_type.id),
                    'room': str(self.room.id),
                    'check_in_date': str(ci),
                    'check_out_date': str(co),
                    'first_name': 'Throttle',
                    'last_name': 'Guest',
                    'email': email,
                    'adults': 1,
                },
                format='json',
            )

        with patch.object(HotelBookingThrottle, 'get_rate', return_value='2/hour'):
            self.assertEqual(book(50, 't1@guest.test').status_code, 201)
            self.assertEqual(book(55, 't2@guest.test').status_code, 201)
            self.assertEqual(book(60, 't3@guest.test').status_code, 429)

    def test_public_hotel_detail_exposes_individual_room_listing(self):
        self.room.description = 'Chambre avec vue sur le lac.'
        self.room.photos = ['https://example.test/room-201.jpg']
        self.room.save(update_fields=['description', 'photos'])

        response = self.client.get(f'/api/v1/hotel/public/hotels/{self.hotel.id}/')

        self.assertEqual(response.status_code, 200, response.content)
        room_data = response.data['rooms'][0]
        self.assertEqual(room_data['id'], str(self.room.id))
        self.assertEqual(room_data['number'], '201')
        self.assertEqual(room_data['description'], 'Chambre avec vue sur le lac.')
        self.assertEqual(room_data['photos'], ['https://example.test/room-201.jpg'])
        self.assertEqual(room_data['capacity_adults'], 2)
        self.assertNotIn('housekeeping_status', room_data)

        room_detail = self.client.get(
            f'/api/v1/hotel/public/hotels/{self.hotel.id}/rooms/{self.room.id}/',
        )
        self.assertEqual(room_detail.status_code, 200, room_detail.content)
        self.assertEqual(room_detail.data['room']['photos'], ['https://example.test/room-201.jpg'])
        self.assertEqual(room_detail.data['hotel']['id'], str(self.hotel.id))

        check_in = date.today() + timedelta(days=2)
        check_out = check_in + timedelta(days=1)
        availability = self.client.get(
            f'/api/v1/hotel/public/hotels/{self.hotel.id}/availability/',
            {
                'room_type': str(self.room_type.id),
                'check_in': str(check_in),
                'check_out': str(check_out),
            },
        )
        self.assertEqual(availability.status_code, 200, availability.content)
        self.assertEqual(availability.data['available_count'], 1)
        self.assertEqual(availability.data['rooms'][0]['number'], self.room.number)

    def test_double_booking_blocked(self):
        from hotel.services import available_rooms
        ci = date.today() + timedelta(days=5)
        co = ci + timedelta(days=2)
        # Première réservation consomme la seule chambre
        first = self.client.post(
            f'/api/v1/hotel/public/hotels/{self.hotel.id}/book/',
            {
                'room_type': str(self.room_type.id),
                'check_in_date': str(ci),
                'check_out_date': str(co),
                'first_name': 'Bob',
                'last_name': 'One',
                'email': 'bob@guest.test',
                'adults': 1,
            },
            format='json',
        )
        self.assertEqual(first.status_code, 201, first.content)
        res = Reservation.objects.filter(hotel=self.hotel).latest('created_at')
        self.assertEqual(res.status, 'PENDING')
        self.assertEqual(res.room_id, self.room.id)
        free = available_rooms(self.hotel, self.room_type.id, ci, co)
        self.assertEqual(list(free), [])
        r2 = self.client.post(
            f'/api/v1/hotel/public/hotels/{self.hotel.id}/book/',
            {
                'room_type': str(self.room_type.id),
                'check_in_date': str(ci),
                'check_out_date': str(co),
                'first_name': 'Carol',
                'last_name': 'Two',
                'email': 'carol@guest.test',
                'adults': 1,
            },
            format='json',
        )
        self.assertEqual(r2.status_code, 400, r2.content)

    def test_cross_tenant_rooms_forbidden(self):
        self.client.force_authenticate(self.other_owner)
        r = self.client.get('/api/v1/hotel/rooms/')
        self.assertEqual(r.status_code, 200, r.content)
        results = r.data if isinstance(r.data, list) else r.data.get('results', [])
        ids = {str(x.get('id') or x.get('pk')) for x in results}
        self.assertNotIn(str(self.room.id), ids)

    def test_calendar_and_reports_endpoints(self):
        self.client.force_authenticate(self.owner)
        cal = self.client.get('/api/v1/hotel/calendar/')
        self.assertEqual(cal.status_code, 200, cal.content)
        self.assertIn('rooms', cal.data)
        self.assertIn('events', cal.data)
        rep = self.client.get('/api/v1/hotel/reports/')
        self.assertEqual(rep.status_code, 200, rep.content)
        self.assertIn('summary', rep.data)
        self.assertIn('daily', rep.data)
        csv_rep = self.client.get('/api/v1/hotel/reports/?export=csv')
        self.assertEqual(csv_rep.status_code, 200, csv_rep.content)
        self.assertIn('text/csv', csv_rep['Content-Type'])
        body = csv_rep.content.decode('utf-8-sig')
        self.assertIn('Occupation moy.', body)
        self.assertIn('ADR', body)
        self.assertIn('RevPAR', body)

    def test_public_directory_lists_lodging_not_restaurants(self):
        from business_categories.models import ModuleKey
        from hotel.models import HotelProfile

        root = BusinessCategory.objects.create(
            name='Hôtellerie et tourisme',
            slug='hotellerie-et-tourisme-public',
            module=ModuleKey.HOTEL,
        )
        resto_cat = BusinessCategory.objects.create(
            name='Restaurant',
            slug='restaurant-sous-hotellerie',
            parent=root,
            module=ModuleKey.HOTEL,
        )
        resto_owner = User.objects.create_user(
            email='resto-pub@hotel.test', password='pass', role='BUSINESS_OWNER',
        )
        resto = Business.objects.create(
            owner=resto_owner,
            primary_category=resto_cat,
            category=resto_cat,
            name='Chez Aline Grill',
            email='aline-grill@hotel.test',
            is_active=True,
            is_verified=True,
        )
        HotelProfile.objects.create(
            business=resto, trade_name='Chez Aline Grill', status='ACTIVE',
        )

        listing = self.client.get('/api/v1/hotel/public/hotels/')
        self.assertEqual(listing.status_code, 200, listing.content)
        names = [row['name'] for row in listing.data]
        self.assertIn('Hôtel Public', names)
        self.assertNotIn('Chez Aline Grill', names)

        hidden = self.client.get(f'/api/v1/hotel/public/hotels/{resto.id}/')
        self.assertEqual(hidden.status_code, 404)
        visible = self.client.get(f'/api/v1/hotel/public/hotels/{self.hotel.id}/')
        self.assertEqual(visible.status_code, 200, visible.content)

    def test_public_identity_uses_profile_not_extra_attributes(self):
        """Étoiles / capacité publiques = HotelProfile + inventaire, pas le JSON Paramètres."""
        self.hotel.extra_attributes = {
            'stars_rating': '3',
            'rooms_count': '200',
            'has_swimming_pool': True,
            'breakfast_included': True,
        }
        self.hotel.save(update_fields=['extra_attributes'])
        profile = self.hotel.hotel_profile
        profile.stars = 1
        profile.stars_verified = 5
        profile.classification_verified = True
        profile.amenities = []
        profile.save()

        detail = self.client.get(f'/api/v1/hotel/public/hotels/{self.hotel.id}/')
        self.assertEqual(detail.status_code, 200, detail.content)
        self.assertEqual(detail.data['stars'], 5)
        self.assertEqual(detail.data['stars_declared'], 1)
        self.assertEqual(detail.data['rooms_count'], 1)
        self.assertEqual(detail.data['rooms_count_declared'], 1)
        self.assertIn('Piscine', detail.data['amenities'])
        self.assertIn('Petit-déjeuner', detail.data['amenities'])

        listing = self.client.get('/api/v1/hotel/public/hotels/')
        row = next(x for x in listing.data if x['id'] == str(self.hotel.id))
        self.assertEqual(row['stars'], 5)
        self.assertEqual(row['rooms_count'], 1)

        self.client.force_authenticate(self.owner)
        me = self.client.get('/api/v1/hotel/profile/me/')
        self.assertEqual(me.status_code, 200, me.content)
        self.assertEqual(me.data['rooms_count'], 1)
        self.assertIn('Piscine', me.data['amenities'])

        saved = self.client.patch(
            '/api/v1/hotel/profile/me/',
            {'amenities': ['Piscine', 'Wi-Fi'], 'stars': 1},
            format='json',
        )
        self.assertEqual(saved.status_code, 200, saved.content)
        self.hotel.refresh_from_db()
        extras = self.hotel.extra_attributes or {}
        self.assertNotIn('stars_rating', extras)
        self.assertNotIn('rooms_count', extras)
        self.assertNotIn('has_swimming_pool', extras)
        self.assertNotIn('breakfast_included', extras)

    def test_platform_hotels_super_admin(self):
        admin = User.objects.create_user(
            email='sa@hotel.test', password='pass', role='SUPER_ADMIN', is_superuser=True,
        )
        self.client.force_authenticate(admin)
        r = self.client.get('/api/v1/hotel/platform/hotels/')
        self.assertEqual(r.status_code, 200, r.content)
        self.assertGreaterEqual(r.data.get('count', 0), 1)

        verify = self.client.post(
            f'/api/v1/hotel/platform/hotels/{self.hotel.id}/verify-classification/',
            {'stars_verified': 4, 'classification_verified': True, 'note': 'Contrôle OT'},
            format='json',
        )
        self.assertEqual(verify.status_code, 200, verify.content)
        self.assertEqual(verify.data.get('stars_verified'), 4)
        self.assertTrue(verify.data.get('classification_verified'))
        from accounts.models import AuditLog
        from hotel.models import HotelAuditLog
        self.assertTrue(
            AuditLog.objects.filter(action='HOTEL_CLASSIFICATION_VERIFIED').exists()
        )
        self.assertTrue(
            HotelAuditLog.objects.filter(
                hotel=self.hotel, action='CLASSIFICATION_VERIFY',
            ).exists()
        )
        self.client.force_authenticate(None)
        public = self.client.get(f'/api/v1/hotel/public/hotels/{self.hotel.id}/')
        self.assertEqual(public.status_code, 200, public.content)
        self.assertEqual(public.data['stars'], 4)
        self.assertTrue(public.data.get('classification_verified'))

    def test_hotel_admin_star_change_unlocks_public_display(self):
        profile = self.hotel.hotel_profile
        profile.stars = 1
        profile.stars_verified = 5
        profile.classification_verified = True
        profile.save()

        locked = self.client.get(f'/api/v1/hotel/public/hotels/{self.hotel.id}/')
        self.assertEqual(locked.status_code, 200, locked.content)
        self.assertEqual(locked.data['stars'], 5)

        self.client.force_authenticate(self.owner)
        saved = self.client.patch(
            '/api/v1/hotel/profile/me/',
            {'stars': 3},
            format='json',
        )
        self.assertEqual(saved.status_code, 200, saved.content)
        self.assertEqual(saved.data['stars'], 3)
        self.assertFalse(saved.data['classification_verified'])
        self.assertEqual(saved.data['display_stars'], 3)

        self.client.force_authenticate(None)
        public = self.client.get(f'/api/v1/hotel/public/hotels/{self.hotel.id}/')
        self.assertEqual(public.status_code, 200, public.content)
        self.assertEqual(public.data['stars'], 3)
        self.assertEqual(public.data['stars_declared'], 3)


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class HotelReservationRefuseMotifTests(TestCase):
    """Refus PENDING : motif obligatoire, stocké et envoyé par email."""

    def setUp(self):
        cat = BusinessCategory.objects.create(name='Hôtel', slug='hotel-refuse-motif')
        self.owner = User.objects.create_user(
            email='owner-refuse@hotel.test', password='pass', role='BUSINESS_OWNER',
        )
        self.hotel = Business.objects.create(
            owner=self.owner,
            primary_category=cat,
            category=cat,
            name='Hôtel Refus',
            email='hotel-refuse@test.bi',
        )
        HotelProfile.objects.get_or_create(
            business=self.hotel,
            defaults={
                'trade_name': 'Hôtel Refus',
                'reservation_reject_email_message': (
                    'Bonjour {guest_name},\nMotif : {reason}\nRéf {reference}\n'
                ),
            },
        )
        perms, level = _role_perms('Réceptionniste')
        role = BusinessRole.objects.create(
            business=self.hotel,
            name='Réceptionniste',
            system_access_level=level,
            permissions=perms,
        )
        self.agent = User.objects.create_user(
            email='agent-refuse@hotel.test', password='pass', role='CUSTOMER',
        )
        BusinessEmployee.objects.create(
            user=self.agent, business=self.hotel, role=role,
            position='Agent', is_active=True,
        )
        self.room_type = RoomType.objects.create(
            hotel=self.hotel, name='Std', base_price=Decimal('30000'),
        )
        self.client_user = User.objects.create_user(
            email='bob-refuse@test.bi', password='pass', role='CUSTOMER', first_name='Bob',
        )
        self.guest = Guest.objects.create(
            hotel=self.hotel, first_name='Bob', last_name='Client',
            email='bob-refuse@test.bi',
            user=self.client_user,
        )
        today = date.today()
        self.reservation = Reservation.objects.create(
            hotel=self.hotel,
            guest=self.guest,
            room_type=self.room_type,
            check_in_date=today + timedelta(days=3),
            check_out_date=today + timedelta(days=5),
            adults=1,
            amount_per_night=Decimal('30000'),
            total_amount=Decimal('60000'),
            status='PENDING',
            payment_status='UNPAID',
            reference='RES-REFUSE-0001',
        )
        self.client = APIClient()

    def test_refuse_without_motif_rejected(self):
        self.client.force_authenticate(self.agent)
        r = self.client.post(
            f'/api/v1/hotel/reservations/{self.reservation.id}/cancel/',
            {},
            format='json',
        )
        self.assertEqual(r.status_code, 400, r.content)
        self.reservation.refresh_from_db()
        self.assertEqual(self.reservation.status, 'PENDING')

    def test_refuse_with_motif_saves_and_emails(self):
        mail.outbox.clear()
        self.client.force_authenticate(self.agent)
        motif = 'Plus de chambres disponibles pour ces dates.'
        r = self.client.post(
            f'/api/v1/hotel/reservations/{self.reservation.id}/cancel/',
            {'reason': motif},
            format='json',
        )
        self.assertEqual(r.status_code, 200, r.content)
        self.reservation.refresh_from_db()
        self.assertEqual(self.reservation.status, 'CANCELLED')
        self.assertEqual(self.reservation.decision_note, motif)
        self.assertTrue(self.reservation.decision_at)
        self.assertIn(f'Refus : {motif}', self.reservation.special_requests or '')
        self.assertTrue(mail.outbox, 'email de refus attendu')
        body = mail.outbox[0].body
        self.assertIn(motif, body)
        from hospital.models import Notification
        notif = Notification.objects.filter(user=self.client_user).order_by('-created_at').first()
        self.assertIsNotNone(notif)
        self.assertIn('refus', (notif.title or '').lower())
        self.assertIn(motif, notif.message or '')
        self.assertIn('/hotels/', notif.message or '')
        self.assertFalse(notif.is_read)


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class HotelReservationRefundThenRefuseTests(TestCase):
    """PAID → refus bloqué → refund → refus OK avec motif."""

    def setUp(self):
        cat = BusinessCategory.objects.create(name='Hôtel', slug='hotel-refund-refuse')
        self.owner = User.objects.create_user(
            email='owner-refund@hotel.test', password='pass', role='BUSINESS_OWNER',
        )
        self.hotel = Business.objects.create(
            owner=self.owner,
            primary_category=cat,
            category=cat,
            name='Hôtel Refund',
            email='hotel-refund@test.bi',
        )
        HotelProfile.objects.get_or_create(business=self.hotel, defaults={'trade_name': 'Hôtel Refund'})
        perms, level = _role_perms('Réceptionniste')
        role = BusinessRole.objects.create(
            business=self.hotel,
            name='Réceptionniste',
            system_access_level=level,
            permissions=perms,
        )
        self.agent = User.objects.create_user(
            email='agent-refund@hotel.test', password='pass', role='CUSTOMER',
        )
        BusinessEmployee.objects.create(
            user=self.agent, business=self.hotel, role=role,
            position='Agent', is_active=True,
        )
        self.client_user = User.objects.create_user(
            email='client-refund@test.bi', password='pass', role='CUSTOMER',
        )
        self.room_type = RoomType.objects.create(
            hotel=self.hotel, name='Std', base_price=Decimal('50000'),
        )
        self.guest = Guest.objects.create(
            hotel=self.hotel, first_name='Sam', last_name='Payé',
            email='client-refund@test.bi', user=self.client_user,
        )
        today = date.today()
        self.reservation = Reservation.objects.create(
            hotel=self.hotel,
            guest=self.guest,
            room_type=self.room_type,
            check_in_date=today + timedelta(days=4),
            check_out_date=today + timedelta(days=6),
            adults=1,
            amount_per_night=Decimal('50000'),
            total_amount=Decimal('100000'),
            status='PENDING',
            payment_status='PAID',
            reference='RES-REFUND-0001',
        )
        self.client = APIClient()

    def test_refuse_paid_blocked_until_refund(self):
        self.client.force_authenticate(self.agent)
        # 1) Refus direct sur PAID → bloqué
        blocked = self.client.post(
            f'/api/v1/hotel/reservations/{self.reservation.id}/cancel/',
            {'reason': 'Chambre indisponible demain.'},
            format='json',
        )
        self.assertEqual(blocked.status_code, 400, blocked.content)
        body = blocked.json() if hasattr(blocked, 'json') else blocked.data
        err = body.get('payment_status') or body.get('code') or str(body)
        self.assertTrue(
            'REFUND' in str(body).upper() or 'Rembours' in str(err),
            msg=body,
        )
        self.reservation.refresh_from_db()
        self.assertEqual(self.reservation.status, 'PENDING')
        self.assertEqual(self.reservation.payment_status, 'PAID')

        # 2) Remboursement
        refund = self.client.post(
            f'/api/v1/hotel/reservations/{self.reservation.id}/refund/',
            {'note': 'Remboursé avant refus'},
            format='json',
        )
        self.assertEqual(refund.status_code, 200, refund.content)
        self.reservation.refresh_from_db()
        self.assertEqual(self.reservation.payment_status, 'REFUNDED')

        # 3) Refus avec motif
        motif = 'Plus de disponibilité après remboursement.'
        refused = self.client.post(
            f'/api/v1/hotel/reservations/{self.reservation.id}/cancel/',
            {'reason': motif},
            format='json',
        )
        self.assertEqual(refused.status_code, 200, refused.content)
        self.reservation.refresh_from_db()
        self.assertEqual(self.reservation.status, 'CANCELLED')
        self.assertEqual(self.reservation.decision_note, motif)
        self.assertIn(f'Refus : {motif}', self.reservation.special_requests or '')
        from hospital.models import Notification
        self.assertTrue(
            Notification.objects.filter(user=self.client_user, title__icontains='refus').exists()
        )


@override_settings(
    EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
    BURUNDIPAY_STUB=True,
)
class HotelReservationNoShowTests(TestCase):
    """CONFIRMED → no-show libère la chambre ; PAID bloque sans refund."""

    def setUp(self):
        cat = BusinessCategory.objects.create(name='Hôtel', slug='hotel-noshow')
        self.owner = User.objects.create_user(
            email='owner-noshow@hotel.test', password='pass', role='BUSINESS_OWNER',
        )
        self.hotel = Business.objects.create(
            owner=self.owner,
            primary_category=cat,
            category=cat,
            name='Hôtel NoShow',
            email='hotel-noshow@test.bi',
        )
        HotelProfile.objects.get_or_create(business=self.hotel, defaults={'trade_name': 'Hôtel NoShow'})
        perms, level = _role_perms('Réceptionniste')
        role = BusinessRole.objects.create(
            business=self.hotel,
            name='Réceptionniste',
            system_access_level=level,
            permissions=perms,
        )
        self.agent = User.objects.create_user(
            email='agent-noshow@hotel.test', password='pass', role='CUSTOMER',
        )
        BusinessEmployee.objects.create(
            user=self.agent, business=self.hotel, role=role,
            position='Agent', is_active=True,
        )
        self.room_type = RoomType.objects.create(
            hotel=self.hotel, name='Dbl', base_price=Decimal('40000'),
        )
        self.room = Room.objects.create(
            hotel=self.hotel, room_type=self.room_type, number='12',
            operational_status='RESERVED',
        )
        self.guest = Guest.objects.create(
            hotel=self.hotel, first_name='No', last_name='Show',
            email='noshow@test.bi',
        )
        today = date.today()
        self.reservation = Reservation.objects.create(
            hotel=self.hotel,
            guest=self.guest,
            room_type=self.room_type,
            room=self.room,
            check_in_date=today,
            check_out_date=today + timedelta(days=2),
            adults=1,
            amount_per_night=Decimal('40000'),
            total_amount=Decimal('80000'),
            status='CONFIRMED',
            payment_status='PAID',
            payment_method='CASH',
            reference='RES-NOSHOW-0001',
        )
        self.client = APIClient()

    def test_no_show_requires_refund_when_paid(self):
        self.client.force_authenticate(self.agent)
        blocked = self.client.post(
            f'/api/v1/hotel/reservations/{self.reservation.id}/no-show/',
            {'note': 'Client absent à 18h'},
            format='json',
        )
        self.assertEqual(blocked.status_code, 400, blocked.content)

        refund = self.client.post(
            f'/api/v1/hotel/reservations/{self.reservation.id}/refund/',
            {'note': 'Remboursement espèces'},
            format='json',
        )
        self.assertEqual(refund.status_code, 200, refund.content)

        ok = self.client.post(
            f'/api/v1/hotel/reservations/{self.reservation.id}/no-show/',
            {'note': 'Client absent à 18h'},
            format='json',
        )
        self.assertEqual(ok.status_code, 200, ok.content)
        self.reservation.refresh_from_db()
        self.room.refresh_from_db()
        self.assertEqual(self.reservation.status, 'NO_SHOW')
        self.assertEqual(self.room.operational_status, 'AVAILABLE')
