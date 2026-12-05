from django.urls import path

from apps.sales import credit_views

from . import views

urlpatterns = [
    path("customers/", credit_views.customers),
    path("credit/obligations/", credit_views.obligations),
    path("credit/repayments/", credit_views.repayments),
    path("products/", views.products),
    path("prices/", views.prices),
    path("stock-receipts/", views.receipts),
    path("sales/", views.sales),
    path("corrections/", views.corrections),
    path("sales/status/<uuid:key>/", views.sale_status),
    path("dashboard/", views.dashboard),
    path("journals/", views.journals),
]
