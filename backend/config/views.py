from django.conf import settings
from django.db import DatabaseError, connection
from django.http import FileResponse, JsonResponse
from django.views.decorators.http import require_GET


def csrf_failure(request, reason=""):
    return JsonResponse({"detail": "Refresh the page and try again."}, status=403)


def denied(request, exception=None):
    return JsonResponse({"detail": "Access denied."}, status=403)


def missing(request, exception=None):
    return JsonResponse({"detail": "Resource not found."}, status=404)


@require_GET
def live(request):
    return JsonResponse({"status": "live"})


@require_GET
def ready(request):
    from django.db.migrations.executor import MigrationExecutor
    try:
        executor = MigrationExecutor(connection)
        if executor.migration_plan(executor.loader.graph.leaf_nodes()) or not (settings.FRONTEND_DIR / "index.html").is_file():
            return JsonResponse({"status": "unavailable"}, status=503)
    except DatabaseError:
        return JsonResponse({"status": "unavailable"}, status=503)
    return JsonResponse({"status": "ready"})


@require_GET
def index(request):
    path = settings.FRONTEND_DIR / "index.html"
    if not path.is_file():
        return JsonResponse({"detail": "Frontend build unavailable."}, status=503)
    return FileResponse(path.open("rb"), content_type="text/html")
