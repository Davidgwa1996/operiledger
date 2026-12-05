"""Invoked only inside the synthetic test settings by the recovery drill."""
from uuid import uuid4

from django.conf import settings

from apps.accounts.factors import enrollment_secret
from apps.accounts.models import Membership, User
from apps.business.models import Business
from apps.catalog.services import create_product
from apps.inventory.services import receive
from apps.ledger.posting import execute
from apps.sales.services import sell
from config.test_settings_guard import is_local_test_database

if settings.SETTINGS_MODULE != "config.settings.test" or not is_local_test_database(settings.DATABASES["default"]):
    raise RuntimeError("Refusing to seed outside the isolated synthetic database")
owner = User.objects.create_user(f"restore-{uuid4().hex}@example.test", uuid4().hex)
enrollment_secret(owner)
shop = Business.objects.create(name="Synthetic restore fixture", owner=owner)
actor = Membership.objects.create(business=shop, user=owner, role="owner", status="approved")
sku, _ = execute(actor, uuid4(), "product", {"sku": "restore", "unit": "litres", "price": "180",
                                      "name": "Recovery fuel"}, create_product)
execute(actor, uuid4(), "stock_receipt", {"product_id": str(sku), "kind": "opening",
                                          "quantity": "100", "purchase_cost": "15000"}, receive)
execute(actor, uuid4(), "sale", {"items": [{"product_id": str(sku), "price_version": 1, "quantity": "10"}],
                                "payments": [{"method": "cash", "amount": "1800"}]}, sell)
