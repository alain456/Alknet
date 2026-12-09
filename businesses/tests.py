from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from business_categories.models import BusinessCategory
from businesses.models import Business, BusinessSubscription, SubscriptionPayment, SubscriptionPlan
from businesses.subscription import ensure_business_subscription, get_or_create_default_plans
from businesses.tenant import filter_queryset_by_hospital_tenant, get_user_tenant_business
from hospital.models import Appointment, DoctorProfile, Specialty

User = get_user_model()


class TenantIsolationTests(TestCase):
    def setUp(self):
        self.category = BusinessCategory.objects.create(name='Hôpital', slug='hopital-tenant')
        self.owner_a = User.objects.create_user(
            email='owner-a@test.bi', password='Pass123456!', role='BUSINESS_OWNER',
        )
        self.owner_b = User.objects.create_user(
            email='owner-b@test.bi', password='Pass123456!', role='BUSINESS_OWNER',
        )
        self.hospital_a = Business.objects.create(
            owner=self.owner_a, primary_category=self.category, name='Hôpital A',
            province='Bujumbura Mairie',
        )
        self.hospital_b = Business.objects.create(
            owner=self.owner_b, primary_category=self.category, name='Hôpital B',
            province='Gitega',
        )
        specialty = Specialty.objects.create(name='Générale')
        patient = User.objects.create_user(
            email='patient-tenant@test.bi', password='Pass123456!', role='CUSTOMER',
        )
        doc_a = User.objects.create_user(
            email='doc-a@test.bi', password='Pass123456!', role='PROFESSIONAL',
        )
        doctor_a = DoctorProfile.objects.create(
            user=doc_a, hospital=self.hospital_a,
            medical_license_number='LIC-A', staff_category='DOCTOR',
        )
        doctor_a.specialties.add(specialty)
        doc_b = User.objects.create_user(
            email='doc-b@test.bi', password='Pass123456!', role='PROFESSIONAL',
        )
        doctor_b = DoctorProfile.objects.create(
            user=doc_b, hospital=self.hospital_b,
            medical_license_number='LIC-B', staff_category='DOCTOR',
        )
        doctor_b.specialties.add(specialty)

        when = timezone.now() + timedelta(days=1)
        Appointment.objects.create(
            hospital=self.hospital_a, doctor=doctor_a, patient=patient,
            patient_contact_name='Patient A', patient_contact_phone='79000001',
            appointment_date=when, reason='A', status='PENDING',
            reference_code='TENANT-A-001',
        )
        Appointment.objects.create(
            hospital=self.hospital_b, doctor=doctor_b, patient=patient,
            patient_contact_name='Patient B', patient_contact_phone='79000002',
            appointment_date=when, reason='B', status='PENDING',
            reference_code='TENANT-B-001',
        )

    def test_owner_sees_only_own_tenant(self):
        self.assertEqual(get_user_tenant_business(self.owner_a).id, self.hospital_a.id)
        qs = filter_queryset_by_hospital_tenant(self.owner_a, Appointment.objects.all())
        self.assertEqual(qs.count(), 1)
        self.assertEqual(qs.first().hospital_id, self.hospital_a.id)

    def test_super_admin_has_no_hospital_tenant_queryset(self):
        admin = User.objects.create_user(
            email='admin@test.bi', password='Pass123456!', role='SUPER_ADMIN',
        )
        qs = filter_queryset_by_hospital_tenant(admin, Appointment.objects.all())
        self.assertEqual(qs.count(), 0)


class SubscriptionGateTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        get_or_create_default_plans()
        self.category = BusinessCategory.objects.create(name='Commerce', slug='commerce-sub')
        self.owner = User.objects.create_user(
            email='sub-owner@test.bi', password='Pass123456!', role='BUSINESS_OWNER',
        )
        self.business = Business.objects.create(
            owner=self.owner, primary_category=self.category, name='Shop Sub',
            province='Bujumbura Mairie',
        )
        ensure_business_subscription(self.business)
        login = self.client.post('/api/v1/accounts/login/', {
            'email': 'sub-owner@test.bi', 'password': 'Pass123456!',
        }, format='json')
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {login.cookies['isoko_access'].value}")

    def test_write_blocked_when_subscription_expired(self):
        from businesses.subscription import update_grace_period_days
        update_grace_period_days(7)
        sub = self.business.subscription
        sub.status = 'EXPIRED'
        sub.ends_at = timezone.now() - timedelta(days=10)
        sub.save(update_fields=['status', 'ends_at', 'updated_at'])

        response = self.client.patch(
            '/api/v1/businesses/me/',
            {'description': 'should be blocked'},
            format='json',
        )
        self.assertEqual(response.status_code, 402)
        self.assertEqual(response.json().get('code'), 'subscription_required')

    def test_write_allowed_during_grace_period(self):
        from businesses.models import PlatformNotification
        from businesses.subscription import update_grace_period_days
        from hospital.models import Notification

        update_grace_period_days(7)
        sub = self.business.subscription
        sub.status = 'ACTIVE'
        sub.ends_at = timezone.now() - timedelta(days=2)
        sub.save(update_fields=['status', 'ends_at', 'updated_at'])

        response = self.client.patch(
            '/api/v1/businesses/me/',
            {'description': 'still open in grace'},
            format='json',
        )
        self.assertNotEqual(response.status_code, 402)
        sub.refresh_from_db()
        self.assertEqual(sub.status, 'GRACE')
        self.assertGreaterEqual(sub.grace_notice_ends_at, sub.ends_at)
        self.assertTrue(PlatformNotification.objects.filter(notification_type='SUBSCRIPTION_GRACE', business=self.business).exists())
        self.assertTrue(Notification.objects.filter(user=self.owner, title__startswith='Période de grâce').exists())

    def test_write_allowed_with_active_subscription(self):
        response = self.client.patch(
            '/api/v1/businesses/me/',
            {'description': 'ok'},
            format='json',
        )
        self.assertIn(response.status_code, (status.HTTP_200_OK, status.HTTP_400_BAD_REQUEST))
        self.assertNotEqual(response.status_code, 402)


class MyBusinessSelectionTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.category = BusinessCategory.objects.create(name='Multi', slug='multi-biz')
        self.owner = User.objects.create_user(
            email='multi@test.bi', password='Pass123456!', role='BUSINESS_OWNER',
        )
        self.b1 = Business.objects.create(
            owner=self.owner, primary_category=self.category, name='Biz One',
            province='Bujumbura Mairie', description='one',
        )
        self.b2 = Business.objects.create(
            owner=self.owner, primary_category=self.category, name='Biz Two',
            province='Gitega', description='two',
        )
        ensure_business_subscription(self.b1)
        ensure_business_subscription(self.b2)
        login = self.client.post('/api/v1/accounts/login/', {
            'email': 'multi@test.bi', 'password': 'Pass123456!',
        }, format='json')
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {login.cookies['isoko_access'].value}")

    def test_patch_targets_business_via_query_param(self):
        response = self.client.patch(
            f'/api/v1/businesses/me/?business={self.b2.id}',
            {'description': 'updated-two'},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.b2.refresh_from_db()
        self.b1.refresh_from_db()
        self.assertEqual(self.b2.description, 'updated-two')
        self.assertEqual(self.b1.description, 'one')


class SubscriptionGraceTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.category = BusinessCategory.objects.create(name='Shop', slug='shop-grace')
        self.owner = User.objects.create_user(
            email='grace-owner@test.bi', password='Pass123456!', role='BUSINESS_OWNER',
        )
        self.admin = User.objects.create_user(
            email='grace-admin@test.bi', password='Pass123456!', role='SUPER_ADMIN',
        )
        self.business = Business.objects.create(
            owner=self.owner, primary_category=self.category, name='Grace Shop',
            province='Bujumbura Mairie',
        )
        ensure_business_subscription(self.business)

    def test_warns_five_days_before_expiry(self):
        from businesses.models import PlatformNotification
        from businesses.subscription import subscription_summary, update_grace_period_days
        from hospital.models import Notification

        update_grace_period_days(5)
        sub = self.business.subscription
        sub.ends_at = timezone.now() + timedelta(days=4)
        sub.status = 'ACTIVE'
        sub.save(update_fields=['status', 'ends_at', 'updated_at'])

        summary = subscription_summary(self.business)
        self.assertTrue(summary['expiry_warning'])
        self.assertFalse(summary['in_grace'])
        self.assertTrue(PlatformNotification.objects.filter(
            notification_type='SUBSCRIPTION_EXPIRING', business=self.business,
        ).exists())
        self.assertTrue(Notification.objects.filter(user=self.owner, title__startswith='Abonnement bientôt expiré').exists())
        subscription_summary(self.business)
        self.assertEqual(
            PlatformNotification.objects.filter(notification_type='SUBSCRIPTION_EXPIRING', business=self.business).count(),
            1,
        )

    def test_super_admin_sets_grace_for_every_business(self):
        login = self.client.post('/api/v1/accounts/login/', {
            'email': 'grace-admin@test.bi', 'password': 'Pass123456!',
        }, format='json')
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {login.cookies['isoko_access'].value}")
        response = self.client.patch(
            '/api/v1/businesses/admin/subscription-settings/',
            {'grace_period_days': 12},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.json()['grace_period_days'], 12)
        self.assertEqual(response.json()['warning_days'], 5)


class AdminSubscriptionActivateSuspendTests(TestCase):
    def setUp(self):
        from django.contrib.auth import get_user_model
        User = get_user_model()
        self.client = APIClient()
        self.admin = User.objects.create_user(
            email='saas-admin@test.bi', password='Pass123456!', role='SUPER_ADMIN', is_staff=True,
        )
        owner = User.objects.create_user(
            email='saas-owner@test.bi', password='Pass123456!', role='BUSINESS_OWNER',
        )
        cat = BusinessCategory.objects.create(name='Shop SaaS', slug='shop-saas-act')
        self.business = Business.objects.create(
            owner=owner, primary_category=cat, name='Boutique SaaS', province='Bujumbura Mairie',
        )
        self.client.force_authenticate(user=self.admin)

    def test_activate_then_suspend(self):
        url = f'/api/v1/businesses/admin/{self.business.id}/subscription/'
        activated = self.client.post(url, {'action': 'activate', 'days': 30, 'plan_code': 'monthly'}, format='json')
        self.assertEqual(activated.status_code, status.HTTP_200_OK, activated.data)
        self.assertEqual(activated.data['status'], 'ACTIVE')
        self.assertFalse(activated.data['is_blocked'])

        suspended = self.client.post(url, {'action': 'suspend'}, format='json')
        self.assertEqual(suspended.status_code, status.HTTP_200_OK, suspended.data)
        self.assertEqual(suspended.data['status'], 'SUSPENDED')
        self.assertTrue(suspended.data['is_blocked'])

        listing = self.client.get('/api/v1/businesses/admin/subscriptions/')
        row = next(r for r in listing.data['results'] if r['business_id'] == str(self.business.id))
        self.assertEqual(row['status'], 'SUSPENDED')
        self.assertTrue(row['is_blocked'])


class PublicClientSearchTests(TestCase):
    def setUp(self):
        owner = User.objects.create_user(email='resto-owner@test.bi', password='Pass123456!', role='BUSINESS_OWNER')
        cat = BusinessCategory.objects.create(name='Restaurant', slug='restaurant-search')
        Business.objects.create(
            owner=owner, primary_category=cat, name='Chez Aline',
            province='Bujumbura Mairie', commune='Mukaza',
            description='Restaurant de grillades',
            verification_status='APPROVED', is_active=True,
        )

    def test_search_restaurant_in_location(self):
        client = APIClient()
        response = client.get('/api/v1/businesses/search/', {'q': 'restaurant', 'location': 'Bujumbura'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        names = [row['title'] for row in response.data['groups']['businesses']]
        self.assertIn('Chez Aline', names)
        href = next(row['href'] for row in response.data['groups']['businesses'] if row['title'] == 'Chez Aline')
        self.assertNotIn('/hotels/', href)

    def test_search_hotel_opens_hotels_directory(self):
        owner = User.objects.create_user(email='hotel-search@test.bi', password='Pass123456!', role='BUSINESS_OWNER')
        cat = BusinessCategory.objects.create(name='Hôtel', slug='hotel-search-href')
        hotel = Business.objects.create(
            owner=owner, primary_category=cat, name='Hôtel du Lac',
            province='Bujumbura Mairie', commune='Mukaza',
            verification_status='APPROVED', is_active=True,
        )
        client = APIClient()
        response = client.get('/api/v1/businesses/search/', {'q': 'hotel'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        match = next(row for row in response.data['groups']['businesses'] if row['title'] == 'Hôtel du Lac')
        self.assertEqual(match['href'], f'/hotels/{hotel.id}')

    def test_phrase_extracts_location(self):
        client = APIClient()
        response = client.get('/api/v1/businesses/search/', {'q': 'restaurant à Bujumbura'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('Bujumbura', response.data['location'])
        self.assertTrue(response.data['groups']['businesses'])

    def test_search_ignores_accents_and_suggest_opens_the_page(self):
        from locations.models import Commune, Province

        owner = User.objects.create_user(email='ecole-owner@test.bi', password='Pass123456!', role='BUSINESS_OWNER')
        cat = BusinessCategory.objects.create(name='École', slug='ecole-search')
        school = Business.objects.create(
            owner=owner, primary_category=cat, name='École du Lac',
            province='Bujumbura Mairie', commune='Mukaza',
            verification_status='APPROVED', is_active=True,
        )
        province = Province.objects.create(name='Bujumbura Mairie', is_active=True)
        Commune.objects.create(province=province, name='Mukaza', is_active=True)
        client = APIClient()
        found = client.get('/api/v1/businesses/search/', {'q': 'ecole'})
        self.assertEqual(found.status_code, status.HTTP_200_OK, found.content)
        self.assertIn('École du Lac', [row['title'] for row in found.data['groups']['businesses']])
        suggested = client.get('/api/v1/businesses/search/suggest/', {'q': 'ecole'})
        self.assertEqual(suggested.status_code, status.HTTP_200_OK, suggested.content)
        match = next(row for row in suggested.data if row['label'] == 'École du Lac')
        self.assertIn(str(school.id), match['href'])
        places = client.get('/api/v1/businesses/search/suggest/', {'place': 'mukaza'})
        self.assertTrue(any(row['label'] == 'Mukaza' and row['kind'] == 'location' for row in places.data))

    def test_missing_location_ranks_by_visitor_position(self):
        owner = User.objects.create_user(email='near-owner@test.bi', password='Pass123456!', role='BUSINESS_OWNER')
        cat = BusinessCategory.objects.get(slug='restaurant-search')
        Business.objects.create(
            owner=owner, primary_category=cat, name='Grill proche',
            province='Bujumbura Mairie', commune='Mukaza',
            latitude=-3.382, longitude=29.364,
            verification_status='APPROVED', is_active=True,
        )
        Business.objects.create(
            owner=owner, primary_category=cat, name='Grill loin',
            province='Gitega', commune='Gitega',
            latitude=-3.426, longitude=29.931,
            verification_status='APPROVED', is_active=True,
        )
        client = APIClient()
        response = client.get('/api/v1/businesses/search/', {'q': 'grill', 'lat': '-3.383', 'lng': '29.365'})
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.content)
        self.assertTrue(response.data['near'])
        names = [row['title'] for row in response.data['groups']['businesses']]
        self.assertLess(names.index('Grill proche'), names.index('Grill loin'))
        close = next(row for row in response.data['groups']['businesses'] if row['title'] == 'Grill proche')
        self.assertIn('km', close['location'])

    def test_search_combines_discovery_filters(self):
        from services.models import Service

        owner = User.objects.create_user(email='service-filter@test.bi', password='Pass123456!', role='BUSINESS_OWNER')
        category = BusinessCategory.objects.create(
            name='Services à domicile', slug='services-domicile-search', module='services',
        )
        business = Business.objects.create(
            owner=owner,
            primary_category=category,
            name='Aide Chez Vous',
            province='Bujumbura Mairie',
            commune='Mukaza',
            latitude=-3.382,
            longitude=29.364,
            verification_status='APPROVED',
            is_active=True,
        )
        Service.objects.create(
            business=business,
            title='Aide à domicile',
            description='Accompagnement quotidien',
            price=25000,
            availability='Lundi-Vendredi 8h-17h',
            rating=4.8,
            reviews_count=10,
            status='ACTIVE',
        )

        response = APIClient().get('/api/v1/businesses/search/', {
            'q': 'aide domicile',
            'province': 'Bujumbura Mairie',
            'commune': 'Mukaza',
            'sector': 'services',
            'available': '1',
            'min_price': '20000',
            'max_price': '30000',
            'min_rating': '4',
            'max_distance': '10',
            'lat': '-3.382',
            'lng': '29.364',
        })

        self.assertEqual(response.status_code, status.HTTP_200_OK, response.content)
        results = response.data['groups']['services']
        self.assertEqual([row['title'] for row in results], ['Aide à domicile'])
        self.assertEqual(results[0]['reviews_count'], 10)
        self.assertTrue(results[0]['available'])
        self.assertEqual(results[0]['commune'], 'Mukaza')
        self.assertIn('services', [item['value'] for item in response.data['filter_options']['sectors']])

    def test_search_exposes_filter_options_before_any_query(self):
        response = APIClient().get('/api/v1/businesses/search/')

        self.assertEqual(response.status_code, status.HTTP_200_OK, response.content)
        self.assertIn('Bujumbura Mairie', response.data['filter_options']['provinces'])
        self.assertIn('Mukaza', response.data['filter_options']['communes'])

    def test_search_returns_public_jobs_rooms_and_open_appointment_slots(self):
        from datetime import time

        from hospital.models import AppointmentSlot, MedicalService
        from hotel.models import Room, RoomType
        from offers.models import Offer

        owner = User.objects.create_user(email='mixed-search@test.bi', password='Pass123456!', role='BUSINESS_OWNER')
        hospital_category = BusinessCategory.objects.create(
            name='Clinique', slug='clinique-mixed-search', module='hospital',
        )
        hospital = Business.objects.create(
            owner=owner, primary_category=hospital_category, name='Clinique Mukaza',
            province='Bujumbura Mairie', commune='Mukaza', verification_status='APPROVED', is_active=True,
        )
        doctor_user = User.objects.create_user(
            email='doctor-mixed-search@test.bi', password='Pass123456!', role='PROFESSIONAL',
            first_name='Aline', last_name='Niyonzima',
        )
        doctor = DoctorProfile.objects.create(
            user=doctor_user, hospital=hospital, medical_license_number='MIXED-SEARCH-001',
        )
        medical_service = MedicalService.objects.create(
            hospital=hospital, name='Bilan basal', indicative_cost=12000, currency='BIF',
        )
        AppointmentSlot.objects.create(
            hospital=hospital, doctor=doctor, title='Consultation générale',
            service=medical_service,
            slot_date=timezone.localdate(), start_time=time(10, 0), end_time=time(10, 30),
            max_patients=2, status='OPEN', is_active=True,
        )

        hotel_category = BusinessCategory.objects.create(
            name='Hôtel', slug='hotel-mixed-search', module='hotel',
        )
        hotel = Business.objects.create(
            owner=owner, primary_category=hotel_category, name='Hôtel Gitega',
            province='Gitega', commune='Gitega', verification_status='APPROVED', is_active=True,
        )
        room_type = RoomType.objects.create(hotel=hotel, name='Suite familiale', base_price=80000)
        Room.objects.create(hotel=hotel, room_type=room_type, number='001', operational_status='RESERVED')
        available_room = Room.objects.create(hotel=hotel, room_type=room_type, number='101')

        Offer.objects.create(
            business=hospital, title='Infirmier généraliste', description='Poste ouvert',
            offer_type='FULL_TIME', status='OPEN', location='Mukaza',
        )

        response = APIClient().get('/api/v1/businesses/search/', {'province': 'Bujumbura Mairie'})

        self.assertEqual(response.status_code, status.HTTP_200_OK, response.content)
        groups = response.data['groups']
        self.assertTrue(groups['appointments'])
        self.assertTrue(groups['jobs'])
        self.assertFalse(groups['rooms'])
        appointment = groups['appointments'][0]
        self.assertNotIn('patient', appointment)
        self.assertIn(f'hospital={hospital.id}', appointment['href'])
        from urllib.parse import parse_qs, urlparse
        job = groups['jobs'][0]
        self.assertEqual(parse_qs(urlparse(job['href']).query).get('q'), ['Infirmier généraliste'])

        suggestions = APIClient().get('/api/v1/businesses/search/suggest/', {'q': 'ba'})
        self.assertEqual(suggestions.status_code, status.HTTP_200_OK, suggestions.content)

        all_results = APIClient().get('/api/v1/businesses/search/', {'q': 'suite familiale'})
        self.assertTrue(all_results.data['groups']['rooms'])
        room_result = all_results.data['groups']['rooms'][0]
        self.assertIn(str(hotel.id), room_result['href'])
        self.assertIn(str(available_room.id), room_result['href'])

    def test_trending_endpoint_returns_recent_and_reviewed_establishments(self):
        from services.models import Service

        owner = User.objects.create_user(email='trend-owner@test.bi', password='Pass123456!', role='BUSINESS_OWNER')
        category = BusinessCategory.objects.create(
            name='Services tendances', slug='services-trending', module='services',
        )
        business = Business.objects.create(
            owner=owner, primary_category=category, name='Prestataire populaire',
            province='Gitega', commune='Gitega', verification_status='APPROVED', is_active=True,
        )
        Service.objects.create(
            business=business, title='Service noté', description='Avis vérifiés',
            rating=4.7, reviews_count=8, status='ACTIVE',
        )

        response = APIClient().get('/api/v1/businesses/trending/')

        self.assertEqual(response.status_code, status.HTTP_200_OK, response.content)
        self.assertIn(str(business.id), [row['id'] for row in response.data['recent']])
        popular = next(row for row in response.data['popular'] if row['id'] == str(business.id))
        self.assertEqual(popular['reviews_count'], 8)


class BurundiPayWebhookSecurityTests(TestCase):
    """
    Le webhook est public (AllowAny, sans authentification JWT) : sa seule
    protection est l'en-tête X-BurundiPay-Webhook-Secret. Si ce secret est vide,
    l'endpoint devient un port ouvert — n'importe qui peut forger status=SUCCESS
    et activer un abonnement ou faire passer une réservation / un RDV pour payé.

    Ces tests verrouillent le comportement fail-closed des deux côtés :
    refus sans secret, acceptation avec le bon secret (pas de sur-blocage).
    """

    URL = '/api/v1/businesses/payments/burundipay/webhook/'

    def setUp(self):
        owner = User.objects.create_user(
            email='webhook-owner@test.bi', password='Pass123456!', role='BUSINESS_OWNER',
        )
        cat = BusinessCategory.objects.create(name='Shop Webhook', slug='shop-webhook-sec')
        self.business = Business.objects.create(
            owner=owner, primary_category=cat, name='Boutique Webhook', province='Bujumbura Mairie',
        )
        self.plan = SubscriptionPlan.objects.create(
            code='webhook-monthly', name='Webhook Mensuel', price_bif=20000, duration_days=30,
        )
        self.payment = SubscriptionPayment.objects.create(
            business=self.business, plan=self.plan, amount_bif=20000,
            payer_phone='79123456', status='AWAITING_PIN',
        )
        self.client = APIClient()

    def _forged_success(self):
        return {'payment_id': str(self.payment.id), 'status': 'SUCCESS', 'provider_reference': 'forged-1'}

    def _assert_not_paid(self):
        self.payment.refresh_from_db()
        self.assertNotEqual(
            self.payment.status, 'SUCCESS',
            'Un webhook non authentifié a activé le paiement — faille de sécurité.',
        )

    @override_settings(BURUNDIPAY_WEBHOOK_SECRET='')
    def test_refuse_si_secret_non_configure(self):
        """C'est le test qui aurait attrapé la faille : secret vide => pas d'opt-out silencieux."""
        response = self.client.post(self.URL, self._forged_success(), format='json')
        self.assertIn(
            response.status_code,
            (status.HTTP_401_UNAUTHORIZED, status.HTTP_503_SERVICE_UNAVAILABLE),
            response.data,
        )
        self._assert_not_paid()

    @override_settings(BURUNDIPAY_WEBHOOK_SECRET='s3cr3t-expected')
    def test_refuse_si_secret_absent_de_la_requete(self):
        response = self.client.post(self.URL, self._forged_success(), format='json')
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED, response.data)
        self._assert_not_paid()

    @override_settings(BURUNDIPAY_WEBHOOK_SECRET='s3cr3t-expected')
    def test_refuse_si_secret_incorrect(self):
        response = self.client.post(
            self.URL, self._forged_success(), format='json',
            HTTP_X_BURUNDIPAY_WEBHOOK_SECRET='mauvais-secret',
        )
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED, response.data)
        self._assert_not_paid()

    @override_settings(BURUNDIPAY_WEBHOOK_SECRET='s3cr3t-expected')
    def test_accepte_avec_le_bon_secret(self):
        """Garde-fou anti-sur-blocage : le prestataire légitime doit toujours passer."""
        import hashlib
        import hmac
        import json
        import time

        raw = json.dumps(self._forged_success()).encode()
        timestamp = str(int(time.time()))
        signature = hmac.new(
            b's3cr3t-expected',
            timestamp.encode() + b'.' + raw,
            hashlib.sha256,
        ).hexdigest()
        response = self.client.post(
            self.URL,
            data=raw,
            content_type='application/json',
            HTTP_X_BURUNDIPAY_WEBHOOK_SECRET='s3cr3t-expected',
            HTTP_X_BURUNDIPAY_TIMESTAMP=timestamp,
            HTTP_X_BURUNDIPAY_SIGNATURE=signature,
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.payment.refresh_from_db()
        self.assertEqual(self.payment.status, 'SUCCESS')


class TenantSlugTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            email='slug-owner@test.bi', password='Pass123456!', role='BUSINESS_OWNER',
        )
        self.category = BusinessCategory.objects.create(
            name='Université slug', slug='universite-slug', module='education',
        )
        self.business = Business.objects.create(
            owner=self.owner, primary_category=self.category, name='Bujumbura International',
            province='Bujumbura Mairie', is_active=True, is_verified=True,
            verification_status='APPROVED',
        )

    def test_slug_is_assigned_from_the_name(self):
        self.assertEqual(self.business.slug, 'bujumbura-international')
        second = Business.objects.create(
            owner=self.owner, primary_category=self.category, name='Bujumbura International',
            province='Bujumbura Mairie',
        )
        self.assertEqual(second.slug, 'bujumbura-international-2')

    def test_known_subdomain_resolves_and_unknown_is_404(self):
        from django.test import RequestFactory
        from config.middleware import TenantSubdomainMiddleware

        middleware = TenantSubdomainMiddleware(lambda request: None)
        request = RequestFactory().get('/', HTTP_HOST=f'{self.business.slug}.isokohub.com')
        self.assertIsNone(middleware.process_request(request))
        self.assertEqual(request.tenant.id, self.business.id)

        missing = RequestFactory().get('/', HTTP_HOST='inconnu.isokohub.com')
        response = middleware.process_request(missing)
        self.assertEqual(response.status_code, 404)

        local = RequestFactory().get('/', HTTP_HOST='localhost:8000')
        self.assertIsNone(middleware.process_request(local))
        self.assertIsNone(local.tenant)

        reserved = RequestFactory().get('/', HTTP_HOST='www.isokohub.com')
        self.assertIsNone(middleware.process_request(reserved))
        self.assertIsNone(reserved.tenant)

    def test_by_slug_points_at_the_public_page_once_approved(self):
        client = APIClient()
        response = client.get(f'/api/v1/businesses/by-slug/{self.business.slug}/')
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.assertEqual(response.data['public_path'], f'/education/establishment/{self.business.id}')

        self.business.is_active = False
        self.business.save(update_fields=['is_active'])
        hidden = client.get(f'/api/v1/businesses/by-slug/{self.business.slug}/')
        self.assertEqual(hidden.status_code, status.HTTP_404_NOT_FOUND)


