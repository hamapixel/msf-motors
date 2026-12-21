import io
import json

from django.core.files.uploadedfile import SimpleUploadedFile

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from catalog.models import MotorcycleChassis, Product, StockMovement
from core.models import Membership, Organization, Shop
from .models import GoodsReceipt, GoodsReceiptLine, PurchaseLine, PurchaseOrder, Supplier


class ProcurementTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.owner = User.objects.create_user(username="purchase-owner", password="ExampleStrongPassword2026!")
        self.admin = User.objects.create_user(username="purchase-admin", password="ExampleStrongPassword2026!")
        self.seller = User.objects.create_user(username="purchase-seller", password="ExampleStrongPassword2026!")
        self.foreign_owner = User.objects.create_user(username="other-business", password="ExampleStrongPassword2026!")
        org = Organization.objects.create(name="MSF", owner=self.owner)
        self.shop = Shop.objects.create(name="GM", organization=org)
        other_org = Organization.objects.create(name="Other", owner=self.foreign_owner)
        self.foreign_shop = Shop.objects.create(name="Other shop", organization=other_org)
        for user, role in [
            (self.owner, Membership.Role.OWNER),
            (self.admin, Membership.Role.ADMIN),
            (self.seller, Membership.Role.SELLER),
        ]:
            Membership.objects.create(user=user, shop=self.shop, role=role)
        self.moto = Product.objects.create(
            shop=self.shop, category="MOTO", name="Jakarta 110",
            brand="Jakarta", model_name="110", stock=3, purchase_price=350000,
            sale_price=425000, created_by=self.owner,
        )
        self.piece = Product.objects.create(
            shop=self.shop, category="PIECE", name="Pneu", stock=5,
            purchase_price=5000, sale_price=8000, created_by=self.owner,
        )
        self.foreign_product = Product.objects.create(
            shop=self.foreign_shop, category="PIECE", name="Secret",
            created_by=self.foreign_owner,
        )
        self.client = Client(enforce_csrf_checks=True)
        self.login(self.owner)

    def login(self, user):
        self.client.force_login(user)
        self.client.get(reverse("csrf"))

    def post(self, name, payload, **kwargs):
        return self.client.post(
            reverse(name, kwargs=kwargs), data=json.dumps(payload),
            content_type="application/json",
            HTTP_X_CSRFTOKEN=self.client.cookies["csrftoken"].value,
        )

    def order(self, lines=None, **overrides):
        payload = {
            "shop_id": self.shop.pk,
            "source": "SOGONIKO",
            "reference": "BC-GM-001",
            "lines": lines or [
                {"product_id": self.moto.pk, "quantity": 30, "unit_cost": 350000},
                {"product_id": self.piece.pk, "quantity": 10, "unit_cost": 5000},
            ],
        }
        payload.update(overrides)
        return self.post("procurement_orders", payload)

    def receipt(self, order, quantities, **overrides):
        rows = list(PurchaseLine.objects.filter(order_id=order["id"]).order_by("pk"))
        payload = {
            "shop_id": self.shop.pk,
            "reference": "BL-GM-001",
            "amount_paid": 0,
            "lines": [{"line_id": row.pk, "quantity": quantities[row.product_id]} for row in rows if row.product_id in quantities],
        }
        payload.update(overrides)
        return self.post("procurement_receive", payload, order_id=order["id"])

    def test_sogoniko_order_does_not_change_stock_until_reception(self):
        created = self.order()
        self.assertEqual(created.status_code, 201)
        order = created.json()["order"]
        self.moto.refresh_from_db()
        self.assertEqual(self.moto.stock, 3)
        self.assertFalse(StockMovement.objects.filter(product=self.moto).exists())
        response = self.receipt(order, {self.moto.pk: 30, self.piece.pk: 10})
        self.assertEqual(response.status_code, 201)
        self.moto.refresh_from_db()
        self.piece.refresh_from_db()
        self.assertEqual((self.moto.stock, self.piece.stock), (33, 15))
        self.assertEqual(PurchaseOrder.objects.get(pk=order["id"]).state, "RECEIVED")
        self.assertEqual(GoodsReceiptLine.objects.count(), 2)
        self.assertEqual(StockMovement.objects.filter(kind="RECEPTION").count(), 2)
        self.assertEqual(response.json()["receipt"]["debt"], 0)

    def test_receiving_in_several_deliveries_does_not_double_count(self):
        order = self.order().json()["order"]
        part = self.receipt(order, {self.moto.pk: 12}, reference="BL-01")
        self.assertEqual(part.status_code, 201)
        self.assertEqual(part.json()["order"]["state"], "PARTIAL")
        duplicate = self.receipt(order, {self.moto.pk: 12}, reference="BL-01")
        self.assertEqual(duplicate.status_code, 409)
        second = self.receipt(order, {self.moto.pk: 18, self.piece.pk: 10}, reference="BL-02")
        self.assertEqual(second.status_code, 201)
        self.assertEqual(second.json()["order"]["state"], "RECEIVED")
        self.assertEqual(GoodsReceipt.objects.count(), 2)
        self.moto.refresh_from_db()
        self.assertEqual(self.moto.stock, 33)
        self.assertEqual(self.receipt(order, {self.moto.pk: 1}, reference="BL-03").status_code, 409)

    def test_more_than_ordered_rejected_atomically(self):
        order = self.order().json()["order"]
        bad = self.receipt(order, {self.moto.pk: 31, self.piece.pk: 5})
        self.assertEqual(bad.status_code, 409)
        self.assertFalse(GoodsReceipt.objects.exists())
        self.assertFalse(StockMovement.objects.exists())
        self.moto.refresh_from_db()
        self.assertEqual(self.moto.stock, 3)
        self.assertEqual(PurchaseLine.objects.get(order_id=order["id"], product=self.moto).received_quantity, 0)

    def test_supplier_purchase_creates_outstanding_debt(self):
        sup = self.post("procurement_suppliers", {
            "shop_id": self.shop.pk, "name": "Fournisseur Bamako", "phone": "70000000"
        })
        self.assertEqual(sup.status_code, 201)
        supplier_id = sup.json()["supplier"]["id"]
        order_resp = self.order(
            source="SUPPLIER", supplier_id=supplier_id,
            lines=[{"product_id": self.piece.pk, "quantity": 10, "unit_cost": 7000}],
        )
        self.assertEqual(order_resp.status_code, 201)
        order = order_resp.json()["order"]
        res = self.receipt(order, {self.piece.pk: 10}, reference="FACT-12", amount_paid=30000)
        self.assertEqual(res.status_code, 201)
        self.assertEqual(res.json()["receipt"]["total_cost"], 70000)
        self.assertEqual(res.json()["receipt"]["debt"], 40000)
        detail = self.client.get(reverse("procurement_detail", kwargs={"order_id": order["id"]}), {"shop_id": self.shop.pk})
        self.assertEqual(detail.json()["order"]["debt"], 40000)
        self.piece.refresh_from_db()
        self.assertEqual(self.piece.stock, 15)
        self.assertEqual(self.piece.purchase_price, 7000)

    def test_paid_amount_cannot_exceed_received_total(self):
        sup = Supplier.objects.create(shop=self.shop, name="Koulikoro")
        order = self.order(source="SUPPLIER", supplier_id=sup.pk, lines=[
            {"product_id": self.piece.pk, "quantity": 2, "unit_cost": 1000}
        ]).json()["order"]
        res = self.receipt(order, {self.piece.pk: 2}, amount_paid=2001)
        self.assertEqual(res.status_code, 400)
        self.assertFalse(GoodsReceipt.objects.exists())

    def test_invalid_supplier_and_cross_shop_product_denied(self):
        external = Supplier.objects.create(shop=self.foreign_shop, name="Secret")
        self.assertEqual(self.order(source="SUPPLIER", supplier_id=external.pk).status_code, 403)
        self.assertEqual(self.order(lines=[
            {"product_id": self.foreign_product.pk, "quantity": 1, "unit_cost": 100}
        ]).status_code, 403)
        self.assertFalse(PurchaseOrder.objects.exists())

    def test_moto_chassis_received_only_with_unique_serials(self):
        self.moto.track_chassis = True
        self.moto.save(update_fields=["track_chassis"])
        order = self.order(lines=[
            {"product_id": self.moto.pk, "quantity": 2, "unit_cost": 355000}
        ]).json()["order"]
        line = PurchaseLine.objects.get(order_id=order["id"])
        res = self.post("procurement_receive", {
            "shop_id": self.shop.pk, "reference": "BL-CHASSIS",
            "lines": [{"line_id": line.pk, "quantity": 2, "chassis_numbers": ["JAK-001"]}],
        }, order_id=order["id"])
        self.assertEqual(res.status_code, 400)
        self.assertFalse(GoodsReceipt.objects.exists())
        res = self.post("procurement_receive", {
            "shop_id": self.shop.pk, "reference": "BL-CHASSIS",
            "lines": [{"line_id": line.pk, "quantity": 2, "chassis_numbers": ["JAK-001", "JAK-002"]}],
        }, order_id=order["id"])
        self.assertEqual(res.status_code, 201)
        self.assertEqual(set(MotorcycleChassis.objects.values_list("number", flat=True)), {"JAK-001", "JAK-002"})
        self.assertEqual(GoodsReceiptLine.objects.get().chassis_numbers, ["JAK-001", "JAK-002"])

    def test_untracked_product_cannot_receive_serial_numbers(self):
        order = self.order(lines=[{"product_id": self.piece.pk, "quantity": 1, "unit_cost": 5000}]).json()["order"]
        line = PurchaseLine.objects.get(order_id=order["id"])
        res = self.post("procurement_receive", {
            "shop_id": self.shop.pk, "reference": "BL-003",
            "lines": [{"line_id": line.pk, "quantity": 1, "chassis_numbers": ["SER-01"]}],
        }, order_id=order["id"])
        self.assertEqual(res.status_code, 400)

    def test_sogoniko_cannot_create_supplier_payment(self):
        order = self.order().json()["order"]
        self.assertEqual(self.receipt(order, {self.moto.pk: 1}, amount_paid=1).status_code, 400)

    def test_roles_permissions_and_shop_isolation(self):
        order = self.order().json()["order"]
        self.login(self.seller)
        self.assertEqual(self.client.get(reverse("procurement_orders"), {"shop_id": self.shop.pk}).status_code, 403)
        self.assertEqual(self.order(reference="BC-2").status_code, 403)
        self.login(self.admin)
        self.assertEqual(self.client.get(reverse("procurement_orders"), {"shop_id": self.foreign_shop.pk}).status_code, 403)
        self.assertEqual(self.post("procurement_receive", {"shop_id": self.foreign_shop.pk}, order_id=order["id"]).status_code, 403)
        self.assertEqual(self.order(reference="BC-2").status_code, 201)
        self.login(self.foreign_owner)
        self.assertEqual(self.client.get(reverse("procurement_detail", kwargs={"order_id": order["id"]}), {"shop_id": self.foreign_shop.pk}).status_code, 404)

    def test_duplicate_reference_and_invalid_lines(self):
        self.assertEqual(self.order().status_code, 201)
        self.assertEqual(self.order().status_code, 409)
        self.assertEqual(self.order(reference="BC-NEW", lines=[
            {"product_id": self.piece.pk, "quantity": 5, "unit_cost": 5000},
            {"product_id": self.piece.pk, "quantity": 4, "unit_cost": 5000},
        ]).status_code, 400)
        self.assertEqual(self.order(reference="BC-INVALID", lines=[
            {"product_id": self.piece.pk, "quantity": True, "unit_cost": 5000},
        ]).status_code, 400)

    def test_order_list_and_supplier_names(self):
        self.order()
        get = self.client.get(reverse("procurement_orders"), {"shop_id": self.shop.pk})
        self.assertEqual(get.status_code, 200)
        self.assertEqual(get.json()["total"], 1)
        self.assertEqual(get.json()["results"][0]["supplier_name"], "Dépôt de Sogoniko")
        self.assertEqual(self.client.get(reverse("procurement_orders"), {"shop_id": self.shop.pk, "state": "invalid"}).status_code, 400)

    def test_no_csrf(self):
        no_csrf = Client(enforce_csrf_checks=True)
        no_csrf.force_login(self.owner)
        self.assertEqual(
            no_csrf.post(reverse("procurement_orders"), data="{}", content_type="application/json").status_code, 403
        )

    def test_csv_import_preview_does_not_modify_stock(self):
        csv_content = "Produit;Quantité;Prix achat\\nPneu;7;6000\\nJakarta 110;2;350000\\n"
        upload = SimpleUploadedFile("stock.csv", csv_content.encode("utf-8"), content_type="text/csv")
        res = self.client.post(reverse("procurement_import_preview"), {
            "shop_id": str(self.shop.pk), "file": upload,
        }, HTTP_X_CSRFTOKEN=self.client.cookies["csrftoken"].value)
        self.assertEqual(res.status_code, 200, res.content)
        self.assertEqual(len(res.json()["results"]), 2)
        self.assertEqual(res.json()["results"][0]["quantity"], 7)
        self.assertFalse(res.json()["errors"])
        self.assertEqual(PurchaseOrder.objects.count(), 0)
        self.moto.refresh_from_db()
        self.assertEqual(self.moto.stock, 3)

    def test_excel_import_preview_and_errors(self):
        from openpyxl import Workbook
        workbook = Workbook()
        sheet = workbook.active
        sheet.append(["Produit", "Quantité", "Prix achat"])
        sheet.append(["Pneu", 4, 5555])
        sheet.append(["Produit inconnu", 4, 6666])
        out = io.BytesIO()
        workbook.save(out)
        upload = SimpleUploadedFile("stock.xlsx", out.getvalue(), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        res = self.client.post(reverse("procurement_import_preview"), {
            "shop_id": str(self.shop.pk), "file": upload,
        }, HTTP_X_CSRFTOKEN=self.client.cookies["csrftoken"].value)
        self.assertEqual(res.status_code, 200, res.content)
        self.assertEqual(len(res.json()["results"]), 1)
        self.assertEqual(res.json()["results"][0]["unit_cost"], 5555)
        self.assertEqual(len(res.json()["errors"]), 1)

    def test_csv_preview_rejects_cross_shop_products(self):
        upload = SimpleUploadedFile("stock.csv", b"Produit;Quantite;Prix achat\\nSecret;3;100\\n", content_type="text/csv")
        res = self.client.post(reverse("procurement_import_preview"), {
            "shop_id": str(self.shop.pk), "file": upload,
        }, HTTP_X_CSRFTOKEN=self.client.cookies["csrftoken"].value)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["results"], [])
        self.assertEqual(len(res.json()["errors"]), 1)
