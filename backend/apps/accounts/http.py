import json
from functools import wraps

from django.core.exceptions import PermissionDenied, ValidationError
from django.http import JsonResponse
from django.utils.cache import add_never_cache_headers
from django.views.decorators.debug import sensitive_post_parameters


def endpoint(*methods):
    def decorate(view):
        @sensitive_post_parameters()
        @wraps(view)
        def wrapped(request, *args, **kwargs):
            try:
                if request.method not in methods:
                    response = JsonResponse({"detail": "Method not allowed."}, status=405)
                    response["Allow"] = ", ".join(methods)
                else:
                    response = view(request, *args, **kwargs)
            except PermissionDenied as exc:
                response = JsonResponse({"detail": str(exc)}, status=403)
            except ValidationError as exc:
                response = JsonResponse({"detail": " ".join(exc.messages)}, status=400)
            add_never_cache_headers(response)
            return response
        return wrapped
    return decorate


def payload(request, required, optional=()):
    if request.content_type != "application/json" or len(request.body) > 16384:
        raise ValidationError("Send a JSON object up to 16 KiB.")
    try:
        data = json.loads(request.body)
    except (ValueError, UnicodeDecodeError) as exc:
        raise ValidationError("Invalid JSON.") from exc
    if not isinstance(data, dict) or not set(required) <= data.keys() <= set(required) | set(optional):
        raise ValidationError("Missing or unsupported fields.")
    return data


def string(data, key, limit, trim=True):
    value = data.get(key, "")
    if not isinstance(value, str) or len(value) > limit or not value or "\x00" in value:
        raise ValidationError(f"Enter a valid {key}.")
    if trim and not value.strip():
        raise ValidationError(f"Enter a valid {key}.")
    return value.strip() if trim else value
