from django.urls import path

from . import supplier_views, views

urlpatterns = [
    path("", views.overview),
    path("accounts/", views.accounts),
    path("receipts/", views.receipts),
    path("matches/", views.matches),
    path("matches/reverse/", views.reverse_match),
    path("timing/", views.timing),
    path("transfers/", views.transfers),
    path("counts/", views.counts),
    path("statements/preview/", views.statement_preview),
    path("statements/", views.imports),
    path("statements/<uuid:batch_id>/original/", views.original_statement),
    path("statements/confirm/", views.statement_confirmation),
    path("shifts/open/", views.shift_open),
    path("shifts/close/", views.shift_close),
    path("shifts/signoff/", views.shift_signoff),
    path("suppliers/", supplier_views.suppliers),
    path("invoices/", supplier_views.invoices),
    path("supplier-payments/", supplier_views.supplier_payments),
    path("supplier-returns/", supplier_views.supplier_returns),
    path("supplier-refunds/", supplier_views.supplier_refunds),
]
