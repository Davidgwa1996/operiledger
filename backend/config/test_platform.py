import json
import re
from pathlib import Path

from django.test import Client
from django.urls import URLResolver, get_resolver, resolve


def test_openapi_routes_resolve():
    spec = json.loads(Path(__file__).with_name("openapi.json").read_text())
    def routes(patterns, prefix=""):
        for pattern in patterns:
            path = prefix + str(pattern.pattern)
            if isinstance(pattern, URLResolver):
                yield from routes(pattern.url_patterns, path)
            elif path.startswith("api/v1/"):
                route = re.sub(r"<\w+:(\w+)>", r"{\1}", path.removeprefix("api/v1"))
                yield route

    assert set(routes(get_resolver().url_patterns)) == set(spec["paths"])
    for path, operations in spec["paths"].items():
        parameters = {p["name"]: p["schema"] for op in operations.values()
                      for p in op.get("parameters", []) if p["in"] == "path"}

        def example(match, parameters=parameters):
            field = parameters[match[1]]
            if field["type"] == "integer":
                return "1"
            if "example" in field:
                return field["example"]
            assert field.get("format") == "uuid"
            return "12345678-1234-5678-9234-567812345678"

        concrete = re.sub(r"\{(\w+)\}", example, path)
        assert resolve("/api/v1" + concrete).func


def test_public_health_and_private_cache_policy():
    client = Client()
    assert client.get("/health/live").json() == {"status": "live"}
    response = client.get("/api/v1/auth/session")
    assert response.json() == {"authenticated": False}
    assert "no-store" in response.headers["Cache-Control"]
    assert response.headers["X-Request-ID"]
    assert "frame-ancestors 'none'" in response.headers["Content-Security-Policy"]
