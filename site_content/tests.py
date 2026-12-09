import uuid

from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase
from rest_framework import status

from .models import ConsentChoice


class ConsentChoiceApiTests(APITestCase):
	def test_public_choice_is_recorded_with_authenticated_user_when_available(self):
		user = get_user_model().objects.create_user(
			email="customer@example.com",
			password="test-password",
			role="CUSTOMER",
		)
		self.client.force_authenticate(user=user)

		response = self.client.post(
			"/api/v1/cms/public/consent/",
			{
				"event_id": str(uuid.uuid4()),
				"choice": "all",
				"visitor_id": str(uuid.uuid4()),
				"policy_version": "1",
			},
			format="json",
		)

		self.assertEqual(response.status_code, status.HTTP_201_CREATED)
		record = ConsentChoice.objects.get()
		self.assertEqual(record.user, user)
		self.assertEqual(record.choice, "all")

	def test_consent_history_is_super_admin_only(self):
		ConsentChoice.objects.create(visitor_id=uuid.uuid4(), choice="essential")
		customer = get_user_model().objects.create_user(
			email="customer@example.com",
			password="test-password",
			role="CUSTOMER",
		)
		self.client.force_authenticate(user=customer)
		denied = self.client.get("/api/v1/cms/admin/consents/")
		self.assertEqual(denied.status_code, status.HTTP_403_FORBIDDEN)

		super_admin = get_user_model().objects.create_user(
			email="admin@example.com",
			password="test-password",
			role="SUPER_ADMIN",
		)
		self.client.force_authenticate(user=super_admin)
		allowed = self.client.get("/api/v1/cms/admin/consents/")
		self.assertEqual(allowed.status_code, status.HTTP_200_OK)
		self.assertEqual(allowed.data["total"], 1)
		self.assertEqual(allowed.data["results"][0]["choice"], "essential")

	def test_retried_event_is_not_recorded_twice(self):
		payload = {
			"event_id": str(uuid.uuid4()),
			"choice": "essential",
			"visitor_id": str(uuid.uuid4()),
			"policy_version": "1",
		}

		first = self.client.post("/api/v1/cms/public/consent/", payload, format="json")
		retry = self.client.post("/api/v1/cms/public/consent/", payload, format="json")

		self.assertEqual(first.status_code, status.HTTP_201_CREATED)
		self.assertEqual(retry.status_code, status.HTTP_200_OK)
		self.assertEqual(ConsentChoice.objects.count(), 1)
