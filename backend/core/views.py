import hashlib
import json

from django.contrib.auth import authenticate, login, logout
from django.core.cache import cache
from django.db import connection
from django.http import JsonResponse
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_POST
from .models import Membership


def _membership(user):
    return Membership.objects.select_related("shop", "shop__organization").filter(user=user, is_active=True).first()


def _profile(user):
    membership = _membership(user)
    if membership is None:
        return None
    return {
        "username": user.get_username(),
        "role": membership.role,
        "shop": {"id": membership.shop_id, "name": membership.shop.name},
        "organization": {"id": membership.shop.organization_id, "name": membership.shop.organization.name},
    }


@require_GET
def health(request):
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
        return JsonResponse({"status": "ok"})
    except Exception:
        return JsonResponse({"status": "unavailable"}, status=503)


@require_GET
@ensure_csrf_cookie
def csrf_token(request):
    return JsonResponse({"ok": True})


@require_POST
def sign_in(request):
    try:
        payload = json.loads(request.body)
        username = payload.get("username", "")
        password = payload.get("password", "")
        if not isinstance(username, str) or not isinstance(password, str):
            return JsonResponse({"detail": "Saisie invalide."}, status=400)
    except (ValueError, UnicodeDecodeError, AttributeError):
        return JsonResponse({"detail": "Requête invalide."}, status=400)

    username = username.strip()
    if not username or not password:
        return JsonResponse({"detail": "Identifiant et mot de passe obligatoires."}, status=400)

    ip = request.META.get("REMOTE_ADDR", "unknown")
    key = "login:" + hashlib.sha256((ip + "|" + username.lower()).encode()).hexdigest()
    failures = cache.get(key, 0)
    if failures >= 5:
        return JsonResponse({"detail": "Trop de tentatives. Réessayez dans 15 minutes."}, status=429)

    user = authenticate(request, username=username, password=password)
    if user is None or not user.is_active:
        cache.set(key, failures + 1, timeout=900)
        return JsonResponse({"detail": "Identifiants incorrects."}, status=401)

    profile = _profile(user)
    if profile is None:
        return JsonResponse({"detail": "Aucun accès actif à une boutique."}, status=403)
    cache.delete(key)
    login(request, user)
    return JsonResponse({"user": profile})


@require_POST
def sign_out(request):
    logout(request)
    return JsonResponse({"ok": True})


@require_GET
def me(request):
    if not request.user.is_authenticated or not request.user.is_active:
        return JsonResponse({"detail": "Authentification requise."}, status=401)
    profile = _profile(request.user)
    if profile is None:
        return JsonResponse({"detail": "Accès boutique désactivé."}, status=403)
    return JsonResponse({"user": profile})


@require_GET
def dashboard(request):
    if not request.user.is_authenticated or not request.user.is_active:
        return JsonResponse({"detail": "Authentification requise."}, status=401)
    profile = _profile(request.user)
    if profile is None:
        return JsonResponse({"detail": "Accès boutique désactivé."}, status=403)
    return JsonResponse({"shop": profile["shop"], "modules_ready": ["auth"], "sales": None, "stock": None})
