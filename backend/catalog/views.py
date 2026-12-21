import json
import re

from django.db import IntegrityError, transaction
from django.db.models import F, Q, Sum
from django.http import JsonResponse
from django.core.paginator import Paginator, EmptyPage
from django.views.decorators.http import require_http_methods

from core.models import Membership, Shop
from .models import MotorcycleChassis, Product, StockMovement


CATEGORIES = set(Product.Category.values)
UNITS = set(Product.Unit.values)
FIELDS = {
    "name": 160, "brand": 90, "model_name": 90, "compatible_models": 200,
    "variant": 90, "sku": 64, "unit": 12,
}
PRICES = {"purchase_price", "sale_price"}
QUANTITIES = {"minimum_stock"}
EDITABLE = set(FIELDS) | PRICES | QUANTITIES | {"is_active"}


def error(detail, status=400):
    return JsonResponse({"detail": detail}, status=status)


def resolve_shop(request, shop_id=None, write=False):
    if not request.user.is_authenticated or not request.user.is_active:
        return None, None, error("Authentification requise.", 401)
    if shop_id is not None:
        try:
            shop_pk = int(shop_id)
            if shop_pk <= 0:
                raise ValueError
        except (TypeError, ValueError):
            return None, None, error("Boutique invalide.")
        shop = Shop.objects.select_related("organization").filter(pk=shop_pk).first()
    else:
        membership = Membership.objects.filter(
            user=request.user, is_active=True
        ).select_related("shop", "shop__organization").order_by("pk").first()
        shop = membership.shop if membership else Shop.objects.select_related("organization").filter(
            organization__owner=request.user
        ).order_by("pk").first()

    if shop is None:
        return None, None, error("Boutique introuvable ou accès refusé.", 403)
    if shop.organization.owner_id == request.user.id:
        role = Membership.Role.OWNER
    else:
        membership = Membership.objects.filter(
            user=request.user, shop=shop, is_active=True
        ).first()
        if not membership:
            return None, None, error("Accès à cette boutique refusé.", 403)
        role = membership.role
    if write and role not in (Membership.Role.OWNER, Membership.Role.ADMIN):
        return None, None, error("Seul un responsable peut modifier les produits.", 403)
    return shop, role, None


def serialize(product):
    return {
        "id": product.pk,
        "shop_id": product.shop_id,
        "category": product.category,
        "name": product.name,
        "brand": product.brand,
        "model_name": product.model_name,
        "compatible_models": product.compatible_models,
        "variant": product.variant,
        "sku": product.sku or "",
        "unit": product.unit,
        "purchase_price": product.purchase_price,
        "sale_price": product.sale_price,
        "stock": product.stock,
        "minimum_stock": product.minimum_stock,
        "track_chassis": product.track_chassis,
        "is_active": product.is_active,
        "created_at": product.created_at.isoformat(),
    }


def body_json(request):
    try:
        result = json.loads(request.body)
        return result if isinstance(result, dict) else None
    except (ValueError, UnicodeDecodeError, TypeError):
        return None


def validated_product(data, existing=None):
    allowed = EDITABLE | ({"category", "opening_quantity", "track_chassis", "chassis_numbers"} if existing is None else set())
    unknown = set(data) - allowed - {"shop_id"}
    if unknown:
        return None, "Champ non autorisé : " + ", ".join(sorted(unknown))
    category = existing.category if existing else data.get("category")
    if category not in CATEGORIES:
        return None, "Choisissez un type : moto, pièce ou accessoire."
    cleaned = {"category": category}
    for key, maximum in FIELDS.items():
        value = data.get(key, getattr(existing, key) if existing else ("PCS" if key == "unit" else ""))
        if key == "sku" and value is None:
            value = ""
        if not isinstance(value, str) or len(value.strip()) > maximum:
            return None, "Valeur incorrecte pour " + key + "."
        value = value.strip()
        if key == "sku":
            value = value.upper() or None
        if key == "unit" and value not in UNITS:
            return None, "Unité de vente invalide."
        cleaned[key] = value

    if category == Product.Category.MOTO:
        if not cleaned["brand"] or not cleaned["model_name"]:
            return None, "La marque et le modèle sont obligatoires pour une moto."
        cleaned["name"] = (cleaned["brand"] + " " + cleaned["model_name"]).strip()[:160]
    elif not cleaned["name"]:
        return None, "Le nom du produit est obligatoire."

    for key in PRICES | QUANTITIES:
        default = 3 if key == "minimum_stock" else 0
        value = data.get(key, getattr(existing, key) if existing else default)
        if type(value) is not int or value < 0 or value > (2_000_000_000_000 if key in PRICES else 1_000_000):
            return None, "Le champ " + key + " doit être un entier positif valide."
        cleaned[key] = value

    if existing is None:
        opening = data.get("opening_quantity", 0)
        tracked = data.get("track_chassis", False)
        raw_chassis = data.get("chassis_numbers", [])
        if type(opening) is not int or not 0 <= opening <= 100000:
            return None, "Quantité initiale incorrecte."
        if type(tracked) is not bool:
            return None, "Suivi des châssis invalide."
        if tracked and category != Product.Category.MOTO:
            return None, "Les châssis sont réservés aux motos."
        if not isinstance(raw_chassis, list) or len(raw_chassis) > 1000:
            return None, "Liste des châssis invalide."
        if any(not isinstance(item, str) for item in raw_chassis):
            return None, "Numéro de châssis invalide."
        chassis = [number.strip().upper() for number in raw_chassis]
        if chassis and (not tracked or len(chassis) != opening):
            return None, "La quantité doit correspondre aux numéros de châssis."
        if tracked and opening != len(chassis):
            return None, "Renseignez un numéro de châssis pour chaque moto initiale."
        if len(chassis) != len(set(chassis)):
            return None, "Un numéro de châssis apparaît plusieurs fois."
        if any(not re.fullmatch(r"[A-Z0-9][A-Z0-9/-]{2,63}", number) for number in chassis):
            return None, "Numéro de châssis incorrect (3 à 64 caractères, lettres/chiffres)."
        cleaned.update({"opening_quantity": opening, "track_chassis": tracked, "chassis_numbers": chassis})
    else:
        active = data.get("is_active", existing.is_active)
        if type(active) is not bool:
            return None, "Statut produit invalide."
        if not active and existing.stock:
            return None, "Impossible d'archiver un produit dont le stock n'est pas nul."
        cleaned["is_active"] = active
    return cleaned, None


@require_http_methods(["GET", "POST"])
def products(request):
    data = body_json(request) if request.method == "POST" else None
    if request.method == "POST" and data is None:
        return error("Le corps doit être un objet JSON.")
    shop_id = data.get("shop_id") if request.method == "POST" else request.GET.get("shop_id")
    shop, role, problem = resolve_shop(request, shop_id, write=request.method == "POST")
    if problem:
        return problem

    if request.method == "GET":
        base = Product.objects.filter(shop=shop, is_active=True)
        stats = {
            "products": base.count(),
            "units": base.aggregate(total=Sum("stock"))["total"] or 0,
            "low_stock": base.filter(stock__gt=0, stock__lte=F("minimum_stock")).count(),
            "out_of_stock": base.filter(stock=0).count(),
        }
        qs = base
        category = request.GET.get("category", "")
        if category and category not in CATEGORIES:
            return error("Catégorie invalide.")
        if category:
            qs = qs.filter(category=category)
        term = request.GET.get("q", "").strip()
        if len(term) > 120:
            return error("Recherche trop longue.")
        if term:
            qs = qs.filter(Q(name__icontains=term) | Q(brand__icontains=term) |
                           Q(model_name__icontains=term) | Q(sku__icontains=term) |
                           Q(compatible_models__icontains=term))
        try:
            page = int(request.GET.get("page", "1"))
            size = int(request.GET.get("page_size", "12"))
            if page < 1 or not 1 <= size <= 50:
                raise ValueError
        except ValueError:
            return error("Pagination invalide.")
        paginator = Paginator(qs.order_by("-created_at", "-pk"), size)
        try:
            result = paginator.page(page)
        except EmptyPage:
            return error("Page introuvable.", 404)
        return JsonResponse({
            "results": [serialize(p) for p in result.object_list],
            "page": page,
            "pages": paginator.num_pages,
            "total": paginator.count,
            "stats": stats,
            "shop": {"id": shop.pk, "name": shop.name},
            "can_edit": role in (Membership.Role.OWNER, Membership.Role.ADMIN),
        })

    cleaned, validation_error = validated_product(data)
    if validation_error:
        return error(validation_error)
    sku = cleaned.get("sku")
    if sku and Product.objects.filter(shop=shop, sku__iexact=sku).exists():
        return error("Cette référence est déjà utilisée dans la boutique.", 409)
    chassis = cleaned.pop("chassis_numbers")
    opening = cleaned.pop("opening_quantity")
    if chassis and MotorcycleChassis.objects.filter(number__in=chassis).exists():
        return error("Un numéro de châssis est déjà enregistré.", 409)
    try:
        with transaction.atomic():
            product = Product.objects.create(shop=shop, created_by=request.user, stock=opening, **cleaned)
            if chassis:
                MotorcycleChassis.objects.bulk_create([
                    MotorcycleChassis(product=product, number=number) for number in chassis
                ])
            if opening:
                StockMovement.objects.create(
                    shop=shop, product=product, kind=StockMovement.Kind.INITIAL,
                    quantity_delta=opening, quantity_after=opening, note="Stock initial",
                    created_by=request.user,
                )
    except IntegrityError:
        return error("Une référence ou un numéro de châssis est déjà enregistré.", 409)
    return JsonResponse({"product": serialize(product)}, status=201)


@require_http_methods(["GET", "PATCH"])
def product_detail(request, product_id):
    data = body_json(request) if request.method == "PATCH" else None
    if request.method == "PATCH" and data is None:
        return error("Le corps doit être un objet JSON.")
    shop, _, problem = resolve_shop(
        request, data.get("shop_id") if request.method == "PATCH" else request.GET.get("shop_id"),
        write=request.method == "PATCH",
    )
    if problem:
        return problem
    product = Product.objects.filter(pk=product_id, shop=shop).first()
    if not product:
        return error("Produit introuvable.", 404)
    if request.method == "GET":
        return JsonResponse({
            "product": serialize(product),
            "chassis": list(product.chassis.values("number", "status")),
            "movements": [{
                "kind": entry.kind,
                "quantity_delta": entry.quantity_delta,
                "quantity_after": entry.quantity_after,
                "date": entry.created_at.isoformat(),
                "user": entry.created_by.get_username(),
            } for entry in product.movements.select_related("created_by")[:15]],
        })

    cleaned, validation_error = validated_product(data, existing=product)
    if validation_error:
        return error(validation_error)
    if cleaned.get("sku") and Product.objects.filter(
        shop=shop, sku__iexact=cleaned["sku"]
    ).exclude(pk=product_id).exists():
        return error("Cette référence est déjà utilisée dans la boutique.", 409)
    try:
        with transaction.atomic():
            locked = Product.objects.select_for_update().get(pk=product_id, shop=shop)
            if not cleaned["is_active"] and locked.stock > 0:
                return error("Impossible d'archiver un produit en stock.", 409)
            for key, value in cleaned.items():
                if key != "category":
                    setattr(locked, key, value)
            locked.save()
            product = locked
    except IntegrityError:
        return error("Une référence est déjà enregistrée.", 409)
    return JsonResponse({"product": serialize(product)})
