import json
from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from core.models import Membership, Organization, Shop
from .models import MotorcycleChassis, Product, StockMovement


class ProductTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.owner = User.objects.create_user(username="owner2", password="SomeSecurePassword2026!")
        self.seller = User.objects.create_user(username="seller2", password="SomeSecurePassword2026!")
        self.admin = User.objects.create_user(username="admin2", password="SomeSecurePassword2026!")
        self.outsider = User.objects.create_user(username="outsider2", password="SomeSecurePassword2026!")
        self.org = Organization.objects.create(name="MSF", owner=self.owner)
        self.shop = Shop.objects.create(organization=self.org, name="GM")
        self.other_shop = Shop.objects.create(organization=self.org, name="Autre boutique")
        self.other_org = Organization.objects.create(name="Externe", owner=self.outsider)
        self.foreign_shop = Shop.objects.create(organization=self.other_org, name="Externe")
        for user, role in [
            (self.owner, Membership.Role.OWNER),
            (self.seller, Membership.Role.SELLER),
            (self.admin, Membership.Role.ADMIN),
        ]:
            Membership.objects.create(shop=self.shop, user=user, role=role)
        self.client = Client(enforce_csrf_checks=True)
        self.login(self.owner)

    def login(self, user):
        self.client.force_login(user)
        self.client.get(reverse("csrf"))

    def json_post(self, data, **kwargs):
        return self.client.post(
            reverse("product_list"),
            data=json.dumps(data), content_type="application/json",
            HTTP_X_CSRFTOKEN=self.client.cookies["csrftoken"].value,
            **kwargs
        )

    def json_patch(self, product_id, data):
        return self.client.patch(
            reverse("product_detail", kwargs={"product_id": product_id}),
            data=json.dumps(data), content_type="application/json",
            HTTP_X_CSRFTOKEN=self.client.cookies["csrftoken"].value,
        )

    def piece(self, **overrides):
        data = {
            "category": "PIECE", "name": "Plaquettes frein", "sku": "PF-11",
            "purchase_price": 1000, "sale_price": 1800, "opening_quantity": 12,
            "minimum_stock": 3,
        }
        data.update(overrides)
        return data

    def test_initial_stock_movement_and_stats(self):
        response = self.json_post(self.piece())
        self.assertEqual(response.status_code, 201)
        product = Product.objects.get(pk=response.json()["product"]["id"])
        self.assertEqual(product.shop, self.shop)
        self.assertEqual(product.stock, 12)
        movement = StockMovement.objects.get(product=product)
        self.assertEqual((movement.quantity_delta, movement.quantity_after, movement.kind),
                         (12, 12, "INITIAL"))
        response = self.client.get(reverse("product_list"))
        self.assertEqual(response.json()["stats"]["units"], 12)
        self.assertTrue(response.json()["can_edit"])

    def test_moto_with_unique_chassis(self):
        data = {
            "category": "MOTO", "brand": "Jakarta", "model_name": "110",
            "opening_quantity": 2, "track_chassis": True,
            "chassis_numbers": ["jka-111", "JKA-112"], "purchase_price": 500000,
            "sale_price": 550000,
        }
        result = self.json_post(data)
        self.assertEqual(result.status_code, 201)
        product_id = result.json()["product"]["id"]
        self.assertEqual(
            set(MotorcycleChassis.objects.filter(product_id=product_id).values_list("number", flat=True)),
            {"JKA-111", "JKA-112"}
        )
        detail = self.client.get(reverse("product_detail", kwargs={"product_id": product_id}))
        self.assertEqual(len(detail.json()["chassis"]), 2)
        self.assertEqual(len(detail.json()["movements"]), 1)

    def test_chassis_mismatch_and_duplicate_rejected(self):
        data = {
            "category": "MOTO", "brand": "Apsonic", "model_name": "125",
            "opening_quantity": 2, "track_chassis": True, "chassis_numbers": ["XYZ123"],
        }
        self.assertEqual(self.json_post(data).status_code, 400)
        self.assertEqual(Product.objects.count(), 0)
        data["chassis_numbers"] = ["XYZ123", "xyz123"]
        self.assertEqual(self.json_post(data).status_code, 400)
        data["chassis_numbers"] = ["XYZ123", "XYZ124"]
        self.assertEqual(self.json_post(data).status_code, 201)
        data["chassis_numbers"] = ["XYZ123", "XYZ125"]
        self.assertEqual(self.json_post(data).status_code, 409)
        self.assertEqual(Product.objects.count(), 1)

    def test_duplicate_sku_case_insensitive(self):
        self.assertEqual(self.json_post(self.piece()).status_code, 201)
        self.assertEqual(self.json_post(self.piece(sku="pf-11")).status_code, 409)
        self.assertEqual(Product.objects.count(), 1)

    def test_optional_sku_allows_more_than_one_product(self):
        self.assertEqual(self.json_post(self.piece(sku="")).status_code, 201)
        self.assertEqual(self.json_post(self.piece(sku="", name="Pneu")).status_code, 201)

    def test_stock_must_be_nonnegative_integer(self):
        for quantity in (-1, 1.5, True, "20"):
            self.assertEqual(self.json_post(self.piece(opening_quantity=quantity)).status_code, 400)
        self.assertEqual(self.json_post(self.piece(sale_price=-1)).status_code, 400)
        self.assertEqual(self.json_post(self.piece(sale_price=2.5)).status_code, 400)
        self.assertEqual(Product.objects.count(), 0)

    def test_edit_is_not_an_invisible_stock_entry(self):
        product = Product.objects.create(
            shop=self.shop, category="PIECE", name="Pneu", stock=5, purchase_price=100,
            sale_price=200, created_by=self.owner,
        )
        self.assertEqual(self.json_patch(product.pk, {"stock": 50}).status_code, 400)
        self.assertEqual(self.json_patch(product.pk, {"opening_quantity": 50}).status_code, 400)
        result = self.json_patch(product.pk, {"sale_price": 300})
        self.assertEqual(result.status_code, 200)
        product.refresh_from_db()
        self.assertEqual(product.sale_price, 300)
        self.assertEqual(product.stock, 5)
        self.assertEqual(StockMovement.objects.filter(product=product).count(), 0)
        self.assertEqual(self.json_patch(product.pk, {"is_active": False}).status_code, 400)

    def test_seller_can_list_but_not_modify(self):
        self.login(self.seller)
        self.assertEqual(self.client.get(reverse("product_list")).status_code, 200)
        self.assertFalse(self.client.get(reverse("product_list")).json()["can_edit"])
        self.assertEqual(self.json_post(self.piece()).status_code, 403)

    def test_admin_only_own_shop(self):
        self.login(self.admin)
        self.assertEqual(self.json_post(self.piece()).status_code, 201)
        self.assertEqual(self.json_post(self.piece(shop_id=self.other_shop.pk)).status_code, 403)
        self.assertEqual(
            self.client.get(reverse("product_list"), {"shop_id": self.other_shop.pk}).status_code, 403
        )

    def test_owner_can_manage_second_shop_but_not_foreign_shop(self):
        self.assertEqual(self.json_post(self.piece(shop_id=self.other_shop.pk)).status_code, 201)
        self.assertEqual(self.json_post(self.piece(shop_id=self.foreign_shop.pk)).status_code, 403)
        self.assertEqual(
            self.client.get(reverse("product_list"), {"shop_id": self.foreign_shop.pk}).status_code, 403
        )

    def test_product_detail_is_shop_isolated(self):
        product = Product.objects.create(
            shop=self.other_shop, category="PIECE", name="Pneu",
            created_by=self.owner
        )
        self.login(self.seller)
        self.assertEqual(
            self.client.get(reverse("product_detail", kwargs={"product_id": product.pk})).status_code,
            404
        )

    def test_filters_pagination_and_alerts(self):
        for i in range(15):
            Product.objects.create(
                shop=self.shop, category="ACCESSOIRE", name=f"Casque {i}",
                stock=0 if i == 0 else 2, minimum_stock=3, created_by=self.owner,
            )
        response = self.client.get(reverse("product_list"), {"q": "Casque", "page_size": 5, "page": 2})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()["results"]), 5)
        self.assertEqual(response.json()["pages"], 3)
        self.assertEqual(response.json()["stats"]["out_of_stock"], 1)
        self.assertEqual(response.json()["stats"]["low_stock"], 14)
        self.assertEqual(self.client.get(reverse("product_list"), {"page_size": 999}).status_code, 400)

    def test_csrf_and_authentication(self):
        self.client.logout()
        self.assertEqual(self.client.get(reverse("product_list")).status_code, 401)
        self.login(self.owner)
        no_csrf = Client(enforce_csrf_checks=True)
        no_csrf.force_login(self.owner)
        self.assertEqual(no_csrf.post(reverse("product_list"), data="{}", content_type="application/json").status_code, 403)

    def test_malformed_payload_cannot_create_product(self):
        self.assertEqual(self.json_post(self.piece(track_chassis=True)).status_code, 400)
        self.assertEqual(self.json_post(self.piece(unknown_field="x")).status_code, 400)
        self.assertEqual(self.json_post(self.piece(name="")).status_code, 400)
