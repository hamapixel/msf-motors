from django.contrib import admin
from django.urls import path, include
from core import views

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/health/", views.health, name="health"),
    path("api/auth/csrf/", views.csrf_token, name="csrf"),
    path("api/auth/login/", views.sign_in, name="sign_in"),
    path("api/auth/logout/", views.sign_out, name="sign_out"),
    path("api/auth/me/", views.me, name="me"),
    path("api/dashboard/", views.dashboard, name="dashboard"),
    path("api/products/", include("catalog.urls")),
    path("api/procurements/", include("procurement.urls")),
]
