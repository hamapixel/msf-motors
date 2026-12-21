from django.urls import path
from . import views

urlpatterns = [
    path("suppliers/", views.suppliers, name="procurement_suppliers"),
    path("orders/", views.orders, name="procurement_orders"),
    path("import-preview/", views.import_preview, name="procurement_import_preview"),
    path("orders/<int:order_id>/", views.order_detail, name="procurement_detail"),
    path("orders/<int:order_id>/receive/", views.receive_order, name="procurement_receive"),
]
