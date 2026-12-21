from django.conf import settings
from django.db import models


class Supplier(models.Model):
    shop = models.ForeignKey("core.Shop", on_delete=models.PROTECT, related_name="suppliers")
    name = models.CharField(max_length=160)
    phone = models.CharField(max_length=40, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["shop", "name"], name="supplier_shop_name_uniq")]
        ordering = ["name", "pk"]


class PurchaseOrder(models.Model):
    class Source(models.TextChoices):
        SOGONIKO = "SOGONIKO", "Dépôt Sogoniko"
        SUPPLIER = "SUPPLIER", "Fournisseur extérieur"

    class State(models.TextChoices):
        DRAFT = "DRAFT", "En attente"
        PARTIAL = "PARTIAL", "Partiellement reçu"
        RECEIVED = "RECEIVED", "Reçu"

    shop = models.ForeignKey("core.Shop", on_delete=models.PROTECT, related_name="purchase_orders")
    source = models.CharField(max_length=12, choices=Source.choices)
    supplier = models.ForeignKey(Supplier, null=True, blank=True, on_delete=models.PROTECT, related_name="orders")
    reference = models.CharField(max_length=64)
    note = models.CharField(max_length=255, blank=True)
    state = models.CharField(max_length=12, choices=State.choices, default=State.DRAFT)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_orders")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["shop", "reference"], name="purchase_shop_ref_uniq")]
        ordering = ["-created_at", "-pk"]


class PurchaseLine(models.Model):
    order = models.ForeignKey(PurchaseOrder, on_delete=models.PROTECT, related_name="lines")
    product = models.ForeignKey("catalog.Product", on_delete=models.PROTECT, related_name="purchase_lines")
    ordered_quantity = models.PositiveIntegerField()
    received_quantity = models.PositiveIntegerField(default=0)
    unit_cost = models.PositiveBigIntegerField(default=0)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["order", "product"], name="purchase_line_product_uniq")]
        ordering = ["pk"]


class GoodsReceipt(models.Model):
    shop = models.ForeignKey("core.Shop", on_delete=models.PROTECT, related_name="goods_receipts")
    order = models.ForeignKey(PurchaseOrder, on_delete=models.PROTECT, related_name="receipts")
    reference = models.CharField(max_length=80)
    note = models.CharField(max_length=255, blank=True)
    total_cost = models.PositiveBigIntegerField(default=0)
    amount_paid = models.PositiveBigIntegerField(default=0)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="goods_receipts")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["shop", "reference"], name="receipt_shop_ref_uniq")]
        ordering = ["-created_at", "-pk"]


class GoodsReceiptLine(models.Model):
    receipt = models.ForeignKey(GoodsReceipt, on_delete=models.PROTECT, related_name="lines")
    purchase_line = models.ForeignKey(PurchaseLine, on_delete=models.PROTECT, related_name="receipt_lines")
    quantity = models.PositiveIntegerField()
    unit_cost = models.PositiveBigIntegerField(default=0)
    chassis_numbers = models.JSONField(default=list)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["receipt", "purchase_line"], name="receipt_purchase_line_uniq")]
        ordering = ["pk"]
