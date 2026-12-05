"""Apply the shipping grants to a transaction-local synthetic role and post a real sale."""
from pathlib import Path
from uuid import uuid4

import pytest
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from psycopg import sql

from apps.ledger.models import Sale
from apps.ledger.test_posting import company, create_product, delivery, order, run, sell


@pytest.mark.django_db
def test_restricted_runtime_can_use_the_migrated_app():
    role = sql.Identifier("ol_test_" + uuid4().hex)
    script = Path(__file__).resolve().parents[2] / "scripts/roles.sql"
    source = "\n".join(line for line in script.read_text().splitlines() if not line.lstrip().startswith("--"))
    with connection.cursor() as cursor:
        cursor.execute(sql.SQL("CREATE ROLE {} NOSUPERUSER NOCREATEDB NOCREATEROLE NOLOGIN").format(role))
        cursor.execute(sql.SQL(source.replace(':"runtime_role"', "{}")).format(
            *[role] * source.count(':"runtime_role"')))
        cursor.execute(sql.SQL("SET LOCAL ROLE {}").format(role))
        cursor.execute("""SELECT has_table_privilege(current_user, 'django_migrations', 'SELECT'),
            has_table_privilege(current_user, 'django_migrations', 'INSERT'),
            has_table_privilege(current_user, 'ledger_sale', 'TRUNCATE'),
            has_table_privilege(current_user, 'ledger_sale', 'DELETE'),
            has_schema_privilege(current_user, 'public', 'CREATE'),
            (SELECT rolsuper OR rolcreaterole OR rolcreatedb FROM pg_roles WHERE rolname=current_user)""")
        assert cursor.fetchone() == (True, False, False, False, False, False)
    executor = MigrationExecutor(connection)
    assert executor.migration_plan(executor.loader.graph.leaf_nodes()) == []
    member = company()
    product = str(run(member, create_product, {"sku":"ROLE","name":"Test fuel","unit":"litres","price":"180"}))
    delivery((member, product), "2", "300", kind="opening")
    sale = Sale.objects.get(pk=run(member, sell, order(product,"1","180")))
    assert sale.total == 180 and sale.cogs == 150
