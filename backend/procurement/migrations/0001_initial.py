from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    initial = True
    dependencies = [
        ("core", "0001_initial"),
        ("catalog", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]
    operations = [
        migrations.CreateModel(name="Supplier", fields=[
            ("id", models.BigAutoField(primary_key=True, serialize=False, auto_created=True, verbose_name="ID")),
            ("name", models.CharField(max_length=160)),
            ("phone", models.CharField(max_length=40, blank=True)),
            ("is_active", models.BooleanField(default=True)),
            ("created_at", models.DateTimeField(auto_now_add=True)),
            ("shop", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="suppliers", to="core.shop")),
        ], options={"ordering": ["name", "pk"], "constraints": [models.UniqueConstraint(fields=("shop", "name"), name="supplier_shop_name_uniq")]}),
        migrations.CreateModel(name="PurchaseOrder", fields=[
            ("id", models.BigAutoField(primary_key=True, serialize=False, auto_created=True, verbose_name="ID")),
            ("source", models.CharField(max_length=12, choices=[("SOGONIKO", "Dépôt Sogoniko"), ("SUPPLIER", "Fournisseur extérieur")])),
            ("reference", models.CharField(max_length=64)),
            ("note", models.CharField(max_length=255, blank=True)),
            ("state", models.CharField(max_length=12, choices=[("DRAFT", "En attente"), ("PARTIAL", "Partiellement reçu"), ("RECEIVED", "Reçu")], default="DRAFT")),
            ("created_at", models.DateTimeField(auto_now_add=True)),
            ("updated_at", models.DateTimeField(auto_now=True)),
            ("created_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="created_orders", to=settings.AUTH_USER_MODEL)),
            ("shop", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="purchase_orders", to="core.shop")),
            ("supplier", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="orders", to="procurement.supplier", blank=True, null=True)),
        ], options={"ordering": ["-created_at", "-pk"], "constraints": [models.UniqueConstraint(fields=("shop", "reference"), name="purchase_shop_ref_uniq")]}),
        migrations.CreateModel(name="PurchaseLine", fields=[
            ("id", models.BigAutoField(primary_key=True, serialize=False, auto_created=True, verbose_name="ID")),
            ("ordered_quantity", models.PositiveIntegerField()),
            ("received_quantity", models.PositiveIntegerField(default=0)),
            ("unit_cost", models.PositiveBigIntegerField(default=0)),
            ("order", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="lines", to="procurement.purchaseorder")),
            ("product", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="purchase_lines", to="catalog.product")),
        ], options={"ordering": ["pk"], "constraints": [models.UniqueConstraint(fields=("order", "product"), name="purchase_line_product_uniq")]}),
        migrations.CreateModel(name="GoodsReceipt", fields=[
            ("id", models.BigAutoField(primary_key=True, serialize=False, auto_created=True, verbose_name="ID")),
            ("reference", models.CharField(max_length=80)),
            ("note", models.CharField(max_length=255, blank=True)),
            ("total_cost", models.PositiveBigIntegerField(default=0)),
            ("amount_paid", models.PositiveBigIntegerField(default=0)),
            ("created_at", models.DateTimeField(auto_now_add=True)),
            ("created_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="goods_receipts", to=settings.AUTH_USER_MODEL)),
            ("order", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="receipts", to="procurement.purchaseorder")),
            ("shop", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="goods_receipts", to="core.shop")),
        ], options={"ordering": ["-created_at", "-pk"], "constraints": [models.UniqueConstraint(fields=("shop", "reference"), name="receipt_shop_ref_uniq")]}),
        migrations.CreateModel(name="GoodsReceiptLine", fields=[
            ("id", models.BigAutoField(primary_key=True, serialize=False, auto_created=True, verbose_name="ID")),
            ("quantity", models.PositiveIntegerField()),
            ("unit_cost", models.PositiveBigIntegerField(default=0)),
            ("chassis_numbers", models.JSONField(default=list)),
            ("purchase_line", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="receipt_lines", to="procurement.purchaseline")),
            ("receipt", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="lines", to="procurement.goodsreceipt")),
        ], options={"ordering": ["pk"], "constraints": [models.UniqueConstraint(fields=("receipt", "purchase_line"), name="receipt_purchase_line_uniq")]}),
    ]
