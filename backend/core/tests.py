import json
from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse
from core.models import Organization, Shop, Membership


class AuthTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username="owner", password="TestPassword2026!")
        org = Organization.objects.create(name="MSF MOTORS", owner=self.user)
        shop = Shop.objects.create(name="GM", organization=org)
        Membership.objects.create(user=self.user, shop=shop, role=Membership.Role.OWNER)
        self.client = Client(enforce_csrf_checks=True)
        self.client.get(reverse("csrf"))
        self.token = self.client.cookies["csrftoken"].value

    def request_login(self, password="TestPassword2026!"):
        return self.client.post(reverse("sign_in"), data=json.dumps({"username": "owner", "password": password}), content_type="application/json", HTTP_X_CSRFTOKEN=self.token)

    def test_login_and_me(self):
        self.assertEqual(self.request_login().status_code, 200)
        response = self.client.get(reverse("me"))
        self.assertEqual(response.json()["user"]["shop"]["name"], "GM")
        self.assertEqual(response.json()["user"]["role"], "OWNER")

    def test_csrf_required(self):
        other = Client(enforce_csrf_checks=True)
        response = other.post(reverse("sign_in"), data=json.dumps({"username": "owner", "password": "TestPassword2026!"}), content_type="application/json")
        self.assertEqual(response.status_code, 403)

    def test_wrong_password(self):
        self.assertEqual(self.request_login("incorrect").status_code, 401)

    def test_dashboard_requires_login(self):
        self.assertEqual(self.client.get(reverse("dashboard")).status_code, 401)

    def test_logout(self):
        self.request_login()
        self.assertEqual(self.client.post(reverse("sign_out"), HTTP_X_CSRFTOKEN=self.client.cookies["csrftoken"].value).status_code, 200)
        self.assertEqual(self.client.get(reverse("me")).status_code, 401)

    def test_disabled_membership(self):
        Membership.objects.update(is_active=False)
        self.assertEqual(self.request_login().status_code, 403)
