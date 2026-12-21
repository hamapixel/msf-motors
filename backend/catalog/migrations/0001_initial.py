from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    initial = True
    dependencies = [
        ("core", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="Product",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("category", models.CharField(choices=[("MOTO", "Moto"), ("PIECE", "Pièce détachée"), ("ACCESSOIRE", "Accessoire")], max_length=12)),
                ("name", models.CharField(max_length=160)),
                ("brand", models.CharField(blank=True, max_length=90)),
                ("model_name", models.CharField(blank=True, max_length=90)),
                ("compatible_models", models.CharField(blank=True, max_length=200)),
                ("variant", models.CharField(blank=True, max_length=90)),
                ("sku", models.CharField(blank=True, max_length=64, null=True)),
                ("unit", models.CharField(choices=[("PCS", "Pièce (PCS)"), ("BOITE", "Boîte"), ("CARTON", "Carton"), ("PAQUET", "Paquet"), ("METRE", "Mètre"), ("LITRE", "Litre")], default="PCS", max_length=12)),
                ("purchase_price", models.PositiveBigIntegerField(default=0)),
                ("sale_price", models.PositiveBigIntegerField(default=0)),
                ("stock", models.PositiveIntegerField(default=0)),
                ("minimum_stock", models.PositiveIntegerField(default=3)),
                ("track_chassis", models.BooleanField(default=False)),
                ("is_active", models.BooleanField(default=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("created_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="created_catalog_products", to=settings.AUTH_USER_MODEL)),
                ("shop", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="products", to="core.shop")),
            ],
            options={
                "ordering": ["-created_at", "-pk"],
                "indexes": [
                    models.Index(fields=["shop", "category", "is_active"], name="catalog_shop_category_idx"),
                    models.Index(fields=["shop", "name"], name="catalog_shop_name_idx"),
                ],
                "constraints": [models.UniqueConstraint(fields=["shop", "sku"], name="unique_product_sku_per_shop")],
            },
        ),
        migrations.CreateModel(
            name="MotorcycleChassis",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("number", models.CharField(max_length=64, unique=True)),
                ("status", models.CharField(choices=[("AVAILABLE", "Disponible"), ("SOLD", "Vendu")], default="AVAILABLE", max_length=12)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("product", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="chassis", to="catalog.product")),
            ],
            options={"ordering": ["number"]},
        ),
        migrations.CreateModel(
            name="StockMovement",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("kind", models.CharField(choices=[("INITIAL", "Stock initial"), ("RECEPTION", "Réception"), ("SALE", "Vente"), ("ADJUSTMENT", "Ajustement"), ("RETURN", "Retour")], max_length=16)),
                ("quantity_delta", models.IntegerField()),
                ("quantity_after", models.PositiveIntegerField()),
                ("note", models.CharField(blank=True, max_length=200)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("created_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to=settings.AUTH_USER_MODEL)),
                ("product", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="movements", to="catalog.product")),
                ("shop", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="stock_movements", to="core.shop")),
            ],
            options={
                "ordering": ["-created_at", "-pk"],
                "indexes": [models.Index(fields=["shop", "created_at"], name="movement_shop_date_idx")],
            },
        ),
    ]
