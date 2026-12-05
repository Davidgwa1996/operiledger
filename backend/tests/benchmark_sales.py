"""Measure a local HTTP sale through Gunicorn against an isolated synthetic PostgreSQL schema."""
import json
import math
import multiprocessing
import os
import secrets
import statistics
import time
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import django
import requests
from django.conf import settings
from django.core.management import call_command
from django.db import connection, connections
from gunicorn.app.base import BaseApplication
from psycopg import sql

URL = "http://127.0.0.1:8788"


class BenchServer(BaseApplication):
    def load_config(self):
        for name, value in (("bind", "127.0.0.1:8788"), ("workers", 2), ("threads", 2), ("loglevel","error")):
            self.cfg.set(name, value)

    def load(self):
        from django.core.wsgi import get_wsgi_application
        return get_wsgi_application()


def main():
    if os.environ.get("DJANGO_SETTINGS_MODULE") != "config.settings.test":
        raise RuntimeError("The benchmark requires isolated PostgreSQL settings.")
    django.setup()
    from config.test_settings_guard import is_local_test_database
    if not is_local_test_database(settings.DATABASES["default"]):
        raise RuntimeError("Unexpected benchmark database.")
    schema = "benchmark_" + uuid4().hex
    with connection.cursor() as cursor:
        cursor.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
    connection.close()
    settings.DATABASES["default"].setdefault("OPTIONS", {})["options"] = "-c search_path=" + schema
    call_command("migrate", interactive=False, verbosity=0)

    from apps.accounts.models import Membership, User
    from apps.business.models import Business
    from apps.catalog.services import create_product
    from apps.inventory.services import receive
    from apps.ledger.models import Product, Sale
    from apps.ledger.posting import execute
    owner = User.objects.create_user("owner@load.test")
    business = Business.objects.create(owner=owner, name="Synthetic workload")
    admin = Membership.objects.create(user=owner, business=business, role="owner", status="approved")
    sku, _ = execute(admin,uuid4(),"product",{"sku":"L","name":"Fuel","price":"180","unit":"litres"},create_product)
    execute(admin,uuid4(),"stock_receipt",{"product_id":str(sku),"quantity":"1000","purchase_cost":"150000","kind":"opening"},receive)
    credentials = []
    for index in range(4):
        email = f"cashier{index}@load.test"
        password = secrets.token_urlsafe(24)
        credentials.append((email, password))
        Membership.objects.create(business=business, user=User.objects.create_user(email,password), status="approved")
    connections.close_all()
    server = multiprocessing.get_context("fork").Process(target=BenchServer().run)
    server.start()
    try:
        for _ in range(100):
            try:
                if requests.get(URL+"/health/live",timeout=1).status_code == 200:
                    break
            except requests.ConnectionError:
                pass
            time.sleep(.1)
        else:
            raise RuntimeError("Benchmark server did not start")
        def cashier(pair):
            times = []
            with requests.Session() as web:
                web.get(URL+"/api/v1/auth/session",timeout=5).raise_for_status()
                login = web.post(URL+"/api/v1/auth/login", json={"email":pair[0],"password":pair[1]},
                                 headers={"X-CSRFToken":web.cookies["csrftoken"]}, timeout=10)
                login.raise_for_status()
                assert login.json()["authenticated"]
                for _ in range(25):
                    start = time.perf_counter()
                    receipt = web.post(URL+"/api/v1/sales/", json={"items":[{"product_id":str(sku),"price_version":1,"quantity":"1"}],
                        "payments":[{"method":"cash","amount":"180"}]},headers={"X-CSRFToken":web.cookies["csrftoken"],
                        "Idempotency-Key":str(uuid4())},timeout=30)
                    receipt.raise_for_status()
                    assert receipt.status_code == 201 and receipt.json()["total"] == "180.00"
                    times.append(time.perf_counter()-start)
            return times
        with ThreadPoolExecutor(max_workers=4) as clients:
            timings=sorted(t for batch in clients.map(cashier, credentials) for t in batch)
        assert Sale.objects.filter(business=business).count()==100 and Product.objects.get(id=sku).available==900
        print(json.dumps({"cashiers":4,"confirmed":len(timings),"p50_ms":round(1000*statistics.median(timings),1),
            "p95_ms":round(1000*timings[math.ceil(.95*len(timings))-1],1),"max_ms":round(1000*timings[-1],1)}))
    finally:
        server.terminate()
        server.join(10)
        if server.is_alive():
            server.kill()
            server.join()


if __name__ == "__main__":
    main()
