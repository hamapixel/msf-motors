import csv
import io
import json
import re
import secrets
import unicodedata
from itertools import islice
from datetime import date

from django.db import IntegrityError, transaction
from django.db.models import F, Q
from django.http import JsonResponse
from django.core.paginator import EmptyPage, Paginator
from django.views.decorators.http import require_http_methods

from catalog.models import MotorcycleChassis, Product, StockMovement
from catalog.views import resolve_shop
from .models import GoodsReceipt, GoodsReceiptLine, PurchaseLine, PurchaseOrder, Supplier


MAX_QUANTITY = 100_000
MAX_PRICE = 2_000_000_000_000
MAX_COST = 9_000_000_000_000_000_000
SERIAL_PATTERN = re.compile(r"[A-Z0-9][A-Z0-9/-]{2,63}")


class DomainError(Exception):
    def __init__(self, message, status=400):
        self.message = message
        self.status = status
        super().__init__(message)


def bad(message, status=400):
    return JsonResponse({"detail": message}, status=status)


def parse_body(request):
    try:
        value = json.loads(request.body)
        return value if isinstance(value, dict) else None
    except (ValueError, UnicodeDecodeError, TypeError):
        return None


def text_field(value, name, max_length, required=False):
    if not isinstance(value, str) or len(value.strip()) > max_length:
        raise DomainError(name + " invalide.")
    value = value.strip()
    if required and not value:
        raise DomainError(name + " obligatoire.")
    return value


def positive_int(value, name, maximum=MAX_QUANTITY, zero=False):
    if type(value) is not int or value < (0 if zero else 1) or value > maximum:
        raise DomainError(name + " doit être un nombre entier valide.")
    return value


def authorized(request, shop_id):
    shop, role, problem = resolve_shop(request, shop_id, write=True)
    # Ces informations financières sont réservées au propriétaire et aux administrateurs.
    return shop, problem


def order_json(order, include_lines=False):
    lines = list(order.lines.select_related("product").all()) if include_lines else []
    receipts = list(order.receipts.all()) if include_lines else []
    total_ordered = sum(line.ordered_quantity for line in lines)
    total_received = sum(line.received_quantity for line in lines)
    result = {
        "id": order.pk,
        "shop_id": order.shop_id,
        "source": order.source,
        "supplier_id": order.supplier_id,
        "supplier_name": order.supplier.name if order.supplier_id else "Dépôt de Sogoniko",
        "reference": order.reference,
        "state": order.state,
        "note": order.note,
        "created_at": order.created_at.isoformat(),
    }
    if include_lines:
        result.update({
            "quantity_ordered": total_ordered,
            "quantity_received": total_received,
            "lines": [{
                "id": line.pk,
                "product_id": line.product_id,
                "name": line.product.name,
                "category": line.product.category,
                "unit": line.product.unit,
                "track_chassis": line.product.track_chassis,
                "ordered_quantity": line.ordered_quantity,
                "received_quantity": line.received_quantity,
                "remaining": line.ordered_quantity - line.received_quantity,
                "unit_cost": line.unit_cost,
            } for line in lines],
            "receipts": [{
                "id": receipt.pk,
                "reference": receipt.reference,
                "total_cost": receipt.total_cost,
                "amount_paid": receipt.amount_paid,
                "created_at": receipt.created_at.isoformat(),
            } for receipt in receipts],
            "received_cost": sum(receipt.total_cost for receipt in receipts),
            "paid": sum(receipt.amount_paid for receipt in receipts),
            "debt": (sum(receipt.total_cost - receipt.amount_paid for receipt in receipts)
                     if order.source == PurchaseOrder.Source.SUPPLIER else 0),
        })
    return result


@require_http_methods(["GET", "POST"])
def suppliers(request):
    data = parse_body(request) if request.method == "POST" else None
    if request.method == "POST" and data is None:
        return bad("Le corps doit être un objet JSON.")
    shop, problem = authorized(request, data.get("shop_id") if data else request.GET.get("shop_id"))
    if problem:
        return problem
    if request.method == "GET":
        qs = Supplier.objects.filter(shop=shop, is_active=True).order_by("name", "pk")
        return JsonResponse({"results": [{
            "id": sup.pk, "name": sup.name, "phone": sup.phone,
        } for sup in qs[:300]]})

    try:
        if set(data) - {"shop_id", "name", "phone"}:
            raise DomainError("Champ fournisseur non autorisé.")
        name = text_field(data.get("name"), "Nom du fournisseur", 160, required=True)
        phone = text_field(data.get("phone", ""), "Téléphone", 40)
        if Supplier.objects.filter(shop=shop, name__iexact=name).exists():
            raise DomainError("Ce fournisseur existe déjà.", 409)
        supplier = Supplier.objects.create(shop=shop, name=name, phone=phone)
    except DomainError as exc:
        return bad(exc.message, exc.status)
    except IntegrityError:
        return bad("Ce fournisseur existe déjà.", 409)
    return JsonResponse({"supplier": {"id": supplier.pk, "name": supplier.name, "phone": supplier.phone}}, status=201)


@require_http_methods(["GET", "POST"])
def orders(request):
    data = parse_body(request) if request.method == "POST" else None
    if request.method == "POST" and data is None:
        return bad("Le corps doit être un objet JSON.")
    shop, problem = authorized(request, data.get("shop_id") if data else request.GET.get("shop_id"))
    if problem:
        return problem
    if request.method == "GET":
        try:
            page = positive_int(int(request.GET.get("page", "1")), "Page", maximum=1_000_000)
        except (ValueError, DomainError):
            return bad("Page invalide.")
        state = request.GET.get("state", "")
        if state and state not in PurchaseOrder.State.values:
            return bad("État de commande invalide.")
        qs = PurchaseOrder.objects.filter(shop=shop).select_related("supplier")
        if state:
            qs = qs.filter(state=state)
        paginator = Paginator(qs.order_by("-created_at", "-pk"), 12)
        try:
            page_obj = paginator.page(page)
        except EmptyPage:
            return bad("Page introuvable.", 404)
        return JsonResponse({
            "results": [order_json(order) for order in page_obj.object_list],
            "page": page, "pages": paginator.num_pages, "total": paginator.count,
        })

    try:
        if set(data) - {"shop_id", "source", "supplier_id", "reference", "note", "lines"}:
            raise DomainError("Champ de commande non autorisé.")
        source = data.get("source")
        if source not in PurchaseOrder.Source.values:
            raise DomainError("Origine non reconnue.")
        supplier = None
        supplier_id = data.get("supplier_id")
        if source == PurchaseOrder.Source.SUPPLIER:
            if type(supplier_id) is not int:
                raise DomainError("Choisissez un fournisseur.")
            supplier = Supplier.objects.filter(shop=shop, is_active=True, pk=supplier_id).first()
            if supplier is None:
                raise DomainError("Fournisseur introuvable dans cette boutique.", 403)
        elif supplier_id not in (None, ""):
            raise DomainError("Sogoniko ne nécessite pas de fournisseur extérieur.")
        reference = text_field(data.get("reference", ""), "Référence", 64)
        if not reference:
            reference = "BC-" + date.today().strftime("%Y%m%d") + "-" + secrets.token_hex(4).upper()
        note = text_field(data.get("note", ""), "Commentaire", 255)
        rows = data.get("lines")
        if not isinstance(rows, list) or not 1 <= len(rows) <= 100:
            raise DomainError("Ajoutez entre 1 et 100 lignes.")
        values = []
        seen = set()
        for row in rows:
            if not isinstance(row, dict) or set(row) - {"product_id", "quantity", "unit_cost"}:
                raise DomainError("Ligne de commande invalide.")
            product_id = positive_int(row.get("product_id"), "Produit")
            quantity = positive_int(row.get("quantity"), "Quantité")
            cost = positive_int(row.get("unit_cost"), "Prix d'achat", maximum=MAX_PRICE, zero=True)
            if product_id in seen:
                raise DomainError("Produit en double : regroupez les quantités.")
            seen.add(product_id)
            values.append((product_id, quantity, cost))
        products = {p.pk: p for p in Product.objects.filter(shop=shop, pk__in=seen, is_active=True)}
        if set(products) != seen:
            raise DomainError("Un produit n'existe pas dans cette boutique.", 403)
        if PurchaseOrder.objects.filter(shop=shop, reference__iexact=reference).exists():
            raise DomainError("Un bon portant cette référence existe déjà.", 409)
        with transaction.atomic():
            order = PurchaseOrder.objects.create(
                shop=shop, source=source, supplier=supplier, reference=reference,
                note=note, created_by=request.user,
            )
            PurchaseLine.objects.bulk_create([
                PurchaseLine(order=order, product=products[product_id],
                             ordered_quantity=quantity, unit_cost=cost)
                for product_id, quantity, cost in values
            ])
    except DomainError as exc:
        return bad(exc.message, exc.status)
    except IntegrityError:
        return bad("La référence de commande existe déjà.", 409)
    return JsonResponse({"order": order_json(order, include_lines=True)}, status=201)


@require_http_methods(["GET"])
def order_detail(request, order_id):
    shop, problem = authorized(request, request.GET.get("shop_id"))
    if problem:
        return problem
    order = PurchaseOrder.objects.select_related("supplier").filter(shop=shop, pk=order_id).first()
    if order is None:
        return bad("Bon introuvable.", 404)
    return JsonResponse({"order": order_json(order, include_lines=True)})


@require_http_methods(["POST"])
def receive_order(request, order_id):
    data = parse_body(request)
    if data is None:
        return bad("Le corps doit être un objet JSON.")
    shop, problem = authorized(request, data.get("shop_id"))
    if problem:
        return problem
    try:
        if set(data) - {"shop_id", "reference", "note", "amount_paid", "lines"}:
            raise DomainError("Champ de réception non autorisé.")
        reference = text_field(data.get("reference"), "Référence du bon de livraison", 80, required=True)
        note = text_field(data.get("note", ""), "Note de réception", 255)
        amount_paid = positive_int(data.get("amount_paid", 0), "Montant payé", maximum=MAX_COST, zero=True)
        entries = data.get("lines")
        if not isinstance(entries, list) or not 1 <= len(entries) <= 100:
            raise DomainError("Renseignez les quantités reçues.")
        expected = {}
        for entry in entries:
            if not isinstance(entry, dict) or set(entry) - {"line_id", "quantity", "chassis_numbers"}:
                raise DomainError("Ligne de réception invalide.")
            line_id = positive_int(entry.get("line_id"), "Ligne")
            quantity = positive_int(entry.get("quantity"), "Quantité")
            serials = entry.get("chassis_numbers", [])
            if not isinstance(serials, list):
                raise DomainError("Numéros de châssis invalides.")
            if line_id in expected:
                raise DomainError("Ligne de réception en double.")
            if any(not isinstance(number, str) for number in serials):
                raise DomainError("Numéro de châssis invalide.")
            serials = [number.strip().upper() for number in serials]
            if len(serials) != len(set(serials)):
                raise DomainError("Numéros de châssis en double.")
            if any(not SERIAL_PATTERN.fullmatch(number) for number in serials):
                raise DomainError("Numéro de châssis incorrect.")
            expected[line_id] = (quantity, serials)
        with transaction.atomic():
            order = PurchaseOrder.objects.select_for_update().select_related("supplier").filter(
                shop=shop, pk=order_id
            ).first()
            if order is None:
                raise DomainError("Commande introuvable.", 404)
            if order.state == PurchaseOrder.State.RECEIVED:
                raise DomainError("Cette commande a déjà été entièrement réceptionnée.", 409)
            if GoodsReceipt.objects.filter(shop=shop, reference__iexact=reference).exists():
                raise DomainError("Ce bon de livraison a déjà été enregistré.", 409)
            purchase_lines = list(PurchaseLine.objects.select_for_update().select_related(
                "product"
            ).filter(order=order, pk__in=expected).order_by("product_id"))
            if {line.pk for line in purchase_lines} != set(expected):
                raise DomainError("Certaines lignes n'appartiennent pas à ce bon.", 403)
            product_ids = [line.product_id for line in purchase_lines]
            products = {p.pk: p for p in Product.objects.select_for_update().filter(
                pk__in=product_ids, shop=shop
            ).order_by("pk")}
            total_cost = 0
            all_serials = []
            for line in purchase_lines:
                quantity, serials = expected[line.pk]
                if quantity > line.ordered_quantity - line.received_quantity:
                    raise DomainError("Quantité reçue supérieure au reste commandé.", 409)
                product = products.get(line.product_id)
                if product is None or not product.is_active:
                    raise DomainError("Produit désactivé ou déplacé.", 409)
                if product.stock + quantity > 2_147_483_647:
                    raise DomainError("Quantité maximale de stock dépassée.")
                if product.track_chassis and len(serials) != quantity:
                    raise DomainError("Un numéro de châssis obligatoire pour chaque moto reçue.")
                if not product.track_chassis and serials:
                    raise DomainError("Ce produit n'utilise pas de numéros de châssis.")
                all_serials.extend(serials)
                total_cost += quantity * line.unit_cost
                if total_cost > MAX_COST:
                    raise DomainError("Montant de réception trop élevé.")
            if len(all_serials) != len(set(all_serials)):
                raise DomainError("Numéro de châssis déjà utilisé dans la réception.")
            if all_serials and MotorcycleChassis.objects.filter(number__in=all_serials).exists():
                raise DomainError("Un numéro de châssis existe déjà.", 409)
            if order.source == PurchaseOrder.Source.SOGONIKO and amount_paid:
                raise DomainError("Un transfert depuis Sogoniko ne crée pas de paiement fournisseur.")
            if amount_paid > total_cost:
                raise DomainError("Le montant payé dépasse le total reçu.")
            receipt = GoodsReceipt.objects.create(
                shop=shop, order=order, reference=reference, note=note,
                total_cost=total_cost, amount_paid=amount_paid, created_by=request.user,
            )
            for line in purchase_lines:
                quantity, serials = expected[line.pk]
                product = products[line.product_id]
                product.stock += quantity
                if order.source == PurchaseOrder.Source.SUPPLIER:
                    product.purchase_price = line.unit_cost
                product.save(update_fields=["stock", "purchase_price", "updated_at"])
                line.received_quantity += quantity
                line.save(update_fields=["received_quantity"])
                GoodsReceiptLine.objects.create(
                    receipt=receipt, purchase_line=line, quantity=quantity,
                    unit_cost=line.unit_cost, chassis_numbers=serials,
                )
                StockMovement.objects.create(
                    shop=shop, product=product, kind=StockMovement.Kind.RECEPTION,
                    quantity_delta=quantity, quantity_after=product.stock,
                    note=("Bon de livraison " + reference)[:200], created_by=request.user,
                )
                if serials:
                    MotorcycleChassis.objects.bulk_create([
                        MotorcycleChassis(product=product, number=number) for number in serials
                    ])
            order.state = (
                PurchaseOrder.State.RECEIVED
                if not PurchaseLine.objects.filter(order=order, received_quantity__lt=F("ordered_quantity")).exists()
                else PurchaseOrder.State.PARTIAL
            )
            order.save(update_fields=["state", "updated_at"])
    except DomainError as exc:
        return bad(exc.message, exc.status)
    except IntegrityError:
        return bad("Cette réception ou un numéro de châssis existe déjà.", 409)
    return JsonResponse({
        "receipt": {
            "id": receipt.pk, "reference": receipt.reference, "total_cost": receipt.total_cost,
            "amount_paid": receipt.amount_paid,
            "debt": receipt.total_cost - receipt.amount_paid if order.source == PurchaseOrder.Source.SUPPLIER else 0,
        },
        "order": order_json(order, include_lines=True),
    }, status=201)


def _normalized_header(value):
    if not isinstance(value, str):
        return ""
    plain = unicodedata.normalize("NFKD", value.strip().lower())
    plain = "".join(ch for ch in plain if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9]+", "_", plain).strip("_")


def _imported_rows(upload):
    filename = upload.name.lower()
    if upload.size > 2_000_000:
        raise DomainError("Fichier trop volumineux (maximum 2 Mo).")
    if filename.endswith(".csv"):
        try:
            text = upload.read().decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise DomainError("Le CSV doit être encodé en UTF-8.") from exc
        first_line = text.splitlines()[0] if text.splitlines() else ""
        delimiter = ";" if first_line.count(";") > first_line.count(",") else ","
        reader = csv.reader(io.StringIO(text), delimiter=delimiter)
        return list(islice(reader, 202))
    if filename.endswith(".xlsx"):
        from openpyxl import load_workbook
        try:
            workbook = load_workbook(upload, read_only=True, data_only=True)
            sheet = workbook.active
            rows = [list(row) for row in islice(sheet.iter_rows(values_only=True), 202)]
            workbook.close()
            return rows
        except Exception as exc:
            raise DomainError("Fichier Excel invalide ou impossible à lire.") from exc
    raise DomainError("Importez un fichier .xlsx ou .csv uniquement.")


@require_http_methods(["POST"])
def import_preview(request):
    shop, problem = authorized(request, request.POST.get("shop_id"))
    if problem:
        return problem
    upload = request.FILES.get("file")
    if upload is None:
        return bad("Choisissez un fichier Excel ou CSV.")
    try:
        rows = _imported_rows(upload)
        if not rows or len(rows) < 2:
            raise DomainError("Le fichier doit contenir une entête et au moins une ligne.")
        if len(rows) > 201:
            raise DomainError("Maximum 200 lignes par import. Divisez le fichier.")
        headers = [_normalized_header(str(value)) for value in rows[0]]
        aliases = {
            "product": {"produit", "article", "nom", "product", "reference", "sku", "code", "designation"},
            "quantity": {"quantite", "qty", "quantity", "qte", "nombre"},
            "unit_cost": {"prix_achat", "prix_unitaire", "prix", "pu", "unit_cost", "cout"},
        }
        indexes = {}
        for key, options in aliases.items():
            found = [i for i, value in enumerate(headers) if value in options]
            if found:
                indexes[key] = found[0]
        if not {"product", "quantity"}.issubset(indexes):
            raise DomainError("En-têtes attendues : Produit et Quantité (optionnel : Prix achat).")
        preview, errors, used = [], [], set()
        for index, row in enumerate(rows[1:], start=2):
            if all(value is None or str(value).strip() == "" for value in row):
                continue
            def cell(name):
                column = indexes.get(name)
                return row[column] if column is not None and column < len(row) else None
            label = str(cell("product") or "").strip()
            if not label:
                errors.append({"row": index, "detail": "Nom ou référence du produit manquant."})
                continue
            matches = Product.objects.filter(shop=shop, is_active=True).filter(
                Q(sku__iexact=label) | Q(name__iexact=label)
            ).order_by("pk")[:2]
            if len(matches) != 1:
                errors.append({"row": index, "detail": "Produit introuvable ou ambigu : " + label[:80]})
                continue
            product = matches[0]
            try:
                raw_qty = cell("quantity")
                raw_cost = cell("unit_cost")
                quantity = positive_int(int(str(raw_qty).strip()), "Quantité")
                cost = product.purchase_price if raw_cost is None or str(raw_cost).strip() == "" else positive_int(
                    int(str(raw_cost).strip().replace(" ", "").replace("\u00a0", "")), "Prix d'achat",
                    maximum=MAX_PRICE, zero=True
                )
            except (ValueError, DomainError):
                errors.append({"row": index, "detail": "Quantité ou prix invalide pour " + label[:80]})
                continue
            if product.pk in used:
                errors.append({"row": index, "detail": "Produit répété : regroupez les quantités de " + label[:80]})
                continue
            used.add(product.pk)
            preview.append({
                "row": index, "product_id": product.pk, "name": product.name,
                "category": product.category, "stock": product.stock,
                "purchase_price": product.purchase_price, "track_chassis": product.track_chassis,
                "unit": product.unit, "quantity": quantity, "unit_cost": cost,
            })
        return JsonResponse({"results": preview, "errors": errors, "total_rows": len(rows) - 1})
    except DomainError as exc:
        return bad(exc.message, exc.status)
