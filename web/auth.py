"""D8: optional dashboard token for the POST and export endpoints.

If ``DASHBOARD_TOKEN`` is not set, nothing is protected (the single-user lab case). When it is set,
POST and export requests need the token in the ``X-Dashboard-Token`` header, in the ``avs_token``
cookie or in the POST body; the first accepted request sets the cookie so the browser keeps working.

The comparison is constant time (``hmac.compare_digest``). The token value is never returned to a
client and never written to a log or an export.
"""

from __future__ import annotations

import hmac
import os
from functools import wraps

from django.http import JsonResponse

TOKEN_ENV = "DASHBOARD_TOKEN"
COOKIE = "avs_token"
HEADER = "X-Dashboard-Token"


def configured():
    return os.environ.get(TOKEN_ENV, "")


def given(request):
    """The token the client sent: header, cookie or body, in that order."""
    return (request.headers.get(HEADER) or request.COOKIES.get(COOKIE)
            or request.POST.get("token") or "")


def token_ok(request):
    value = configured()
    if not value:
        return True
    return hmac.compare_digest(value, given(request))


def require_token(view):
    """Decorator for the POST and export views (D8)."""
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        value = configured()
        if not value:
            return view(request, *args, **kwargs)
        if not token_ok(request):
            return JsonResponse({"error": "dashboard token required", "status": "unauthorized"},
                                status=401)
        response = view(request, *args, **kwargs)
        if request.COOKIES.get(COOKIE) != value and hasattr(response, "set_cookie"):
            response.set_cookie(COOKIE, value, httponly=True, samesite="Lax", secure=request.is_secure())
        return response
    return wrapper
