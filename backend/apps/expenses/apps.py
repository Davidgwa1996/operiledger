from django.apps import AppConfig
from django.db.models.signals import post_save


def install_categories(sender, instance, created, raw, using, **kwargs):
    if created and not raw:
        from .defaults import create_defaults
        from .models import Category
        create_defaults(Category, instance.pk, using)


class ExpensesConfig(AppConfig):
    name = "apps.expenses"

    def ready(self):
        post_save.connect(install_categories, sender="business.Business", dispatch_uid="operiledger_expense_defaults")
