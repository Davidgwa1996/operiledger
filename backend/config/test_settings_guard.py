"""Shared validation for fully synthetic integration environments."""
def is_local_test_database(database):
    return (database["HOST"], database["NAME"], database["USER"]) == (
        "test-db", "operiledger_test", "test_runner",
    )
