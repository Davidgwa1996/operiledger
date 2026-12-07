from django.urls import include, path, re_path

from . import views

urlpatterns = [
    path("health/live", views.live), path("health/ready", views.ready),
    path("api/v1/", include("apps.accounts.urls")), path("api/v1/", include("apps.ledger.urls")),
    path("api/v1/", include("apps.expenses.views")),
    path("api/v1/", include("apps.inventory.views")),
    path("api/v1/", include("apps.returns.views")),
    path("api/v1/", include("apps.investigations.views")),
    path("api/v1/", include("apps.notifications.views")),
    path("api/v1/reconciliation/", include("apps.reconciliation.urls")),
    path("api/v1/", include("apps.reports.views")),
    path("api/v1/", include("apps.business.views")),
    re_path(r"^(?:|welcome|login|register|join|recover-account|sale|inventory|sales|journal|team|expenses|reconciliation|investigations|reports|settings|account|help)/?$", views.index),
]
handler403 = views.denied
handler404 = views.missing
