from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient
from django.utils import timezone

from business_categories.models import BusinessCategory
from businesses.models import Business, SubscriptionPayment, SubscriptionPlan
from orders.models import CashCollection
from retail.models import RetailOrder
from services.models import Service
from site_content.models import ContactMessage

User = get_user_model()


class AdminDashboardQueueAndSearchTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.admin = User.objects.create_user(
            email='super-queue@test.bi', password='Pass123456!', role='SUPER_ADMIN',
            first_name='Super', last_name='Admin',
        )
        self.finance = User.objects.create_user(
            email='finance-queue@test.bi', password='Pass123456!', role='PLATFORM_FINANCE',
        )
        self.support = User.objects.create_user(
            email='support-queue@test.bi', password='Pass123456!', role='PLATFORM_SUPPORT',
            first_name='Aide', last_name='Hub',
        )
        self.owner = User.objects.create_user(
            email='owner-queue@test.bi', password='Pass123456!', role='BUSINESS_OWNER',
            first_name='Aline', last_name='Ndayishimiye',
        )
        category = BusinessCategory.objects.create(name='Commerce test', slug='commerce-queue')
        self.business = Business.objects.create(
            owner=self.owner,
            primary_category=category,
            name='Boutique Karera',
            email='karera@test.bi',
            verification_status='PENDING',
            is_verified=False,
        )
        Service.objects.create(
            business=self.business,
            title='Livraison express Karera',
            description='Course en ville',
            status='DRAFT',
        )
        ContactMessage.objects.create(
            name='Client Karera',
            email='client.karera@test.bi',
            subject='Question boutique Karera',
            message='Le colis est-il parti ?',
        )

    def _login(self, user):
        self.client.force_authenticate(user=user)

    def test_dashboard_queue_counts(self):
        self._login(self.admin)
        response = self.client.get('/api/v1/analytics/dashboard-stats/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        queue = response.data.get('queue') or {}
        self.assertGreaterEqual(queue.get('pending_businesses'), 1)
        self.assertGreaterEqual(queue.get('contact_unread'), 1)
        self.assertGreaterEqual(queue.get('services_draft'), 1)
        self.assertIn('subscriptions_grace', queue)
        self.assertIn('subscriptions_expired', queue)

    def test_dashboard_financial_series_uses_paid_sales_and_subscription_payments(self):
        now = timezone.now()
        retail_order = RetailOrder.objects.create(
            retail_business=self.business,
            patient_name='Client test',
            patient_email='client@test.bi',
        )
        collection_fields = {
            'business': self.business,
            'source': CashCollection.SOURCE_RETAIL,
            'source_order': ContentType.objects.get_for_model(RetailOrder),
            'source_object_id': retail_order.id,
            'source_order_ref': retail_order.reference,
            'currency': 'BIF',
            'method': 'CASH',
            'collected_at': now,
        }
        CashCollection.objects.create(amount=12000, status='COLLECTED', **collection_fields)
        CashCollection.objects.create(amount=2000, status='REFUNDED', **collection_fields)
        plan = SubscriptionPlan.objects.create(code='dashboard-test', name='Plan test', price_bif=5000)
        SubscriptionPayment.objects.create(
            business=self.business,
            plan=plan,
            amount_bif=5000,
            payer_phone='+25700000000',
            status='SUCCESS',
            paid_at=now,
        )

        self._login(self.admin)
        response = self.client.get('/api/v1/analytics/dashboard-stats/')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        current_month = response.data['financial_months'][-1]
        self.assertEqual(current_month['month'], now.strftime('%Y-%m'))
        self.assertEqual(current_month['sales_bif'], 10000)
        self.assertEqual(current_month['subscription_revenue_bif'], 5000)
        self.assertEqual(current_month['transactions'], 1)

    def test_admin_search_returns_businesses_users_and_messages(self):
        self._login(self.admin)
        response = self.client.get('/api/v1/analytics/admin-search/', {'q': 'Karera'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        groups = {row['key']: row for row in response.data.get('groups') or []}
        self.assertIn('businesses', groups)
        self.assertIn('messages', groups)
        self.assertTrue(any('Boutique Karera' in item['title'] for item in groups['businesses']['items']))
        self.assertTrue(any('Question boutique Karera' in item['title'] for item in groups['messages']['items']))

        users = self.client.get('/api/v1/analytics/admin-search/', {'q': 'Aline'})
        user_groups = {row['key']: row for row in users.data.get('groups') or []}
        self.assertIn('users', user_groups)
        self.assertTrue(any('Aline' in item['title'] for item in user_groups['users']['items']))

    def test_support_search_hides_businesses(self):
        self._login(self.support)
        response = self.client.get('/api/v1/analytics/admin-search/', {'q': 'Karera'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        keys = [row['key'] for row in response.data.get('groups') or []]
        self.assertNotIn('businesses', keys)
        self.assertIn('messages', keys)

    def test_finance_can_call_search_without_catalog_hits(self):
        self._login(self.finance)
        response = self.client.get('/api/v1/analytics/admin-search/', {'q': 'Karera'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        keys = [row['key'] for row in response.data.get('groups') or []]
        self.assertEqual(keys, [])
