from django.conf import settings
from django.db import models


class Product(models.Model):
    class Category(models.TextChoices):
        MOTO = "MOTO", "Moto"
        PIECE = "PIECE", "Pièce détachée"
        ACCESSOIRE = "ACCESSOIRE", "Accessoire"

    class Unit(models.TextChoices):
        PCS = "PCS", "Pièce (PCS)"
        BOITE = "BOITE", "Boîte"
        CARTON = "CARTON", "Carton"
        PAQUET = "PAQUET", "Paquet"
        METRE = "METRE", "Mètre"
        LITRE = "LITRE", "Litre"

    shop = models.ForeignKey("core.Shop", on_delete=models.PROTECT, related_name="products")
    category = models.CharField(max_length=12, choices=Category.choices)
    name = models.CharField(max_length=160)
    brand = models.CharField(max_length=90, blank=True)
    model_name = models.CharField(max_length=90, blank=True)
    compatible_models = models.CharField(max_length=200, blank=True)
    variant = models.CharField(max_length=90, blank=True)
    sku = models.CharField(max_length=64, blank=True, null=True)
    unit = models.CharField(max_length=12, choices=Unit.choices, default=Unit.PCS)
    purchase_price = models.PositiveBigIntegerField(default=0)
    sale_price = models.PositiveBigIntegerField(default=0)
    stock = models.PositiveIntegerField(default=0)
    minimum_stock = models.PositiveIntegerField(default=3)
    track_chassis = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_catalog_products")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["shop", "sku"], name="unique_product_sku_per_shop")]
        indexes = [
            models.Index(fields=["shop", "category", "is_active"], name="catalog_shop_category_idx"),
            models.Index(fields=["shop", "name"], name="catalog_shop_name_idx"),
        ]
        ordering = ["-created_at", "-pk"]

    def __str__(self):
        return self.name


class MotorcycleChassis(models.Model):
    class Status(models.TextChoices):
        AVAILABLE = "AVAILABLE", "Disponible"
        SOLD = "SOLD", "Vendu"

    product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name="chassis")
    number = models.CharField(max_length=64, unique=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.AVAILABLE)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["number"]

    def __str__(self):
        return self.number


class StockMovement(models.Model):
    class Kind(models.TextChoices):
        INITIAL = "INITIAL", "Stock initial"
        RECEPTION = "RECEPTION", "Réception"
        SALE = "SALE", "Vente"
        ADJUSTMENT = "ADJUSTMENT", "Ajustement"
        RETURN = "RETURN", "Retour"

    shop = models.ForeignKey("core.Shop", on_delete=models.PROTECT, related_name="stock_movements")
    product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name="movements")
    kind = models.CharField(max_length=16, choices=Kind.choices)
    quantity_delta = models.IntegerField()
    quantity_after = models.PositiveIntegerField()
    note = models.CharField(max_length=200, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-pk"]
        indexes = [models.Index(fields=["shop", "created_at"], name="movement_shop_date_idx")]
