"""Temporary lock-out after repeated failed administrator logins."""
from django.core.cache import cache
from django.http import HttpResponse

from .i18n import tr

MAX_FAILURES = 5
LOCK_SECONDS = 15 * 60


class AdminLoginThrottle:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if not (request.method == "POST" and request.path.rstrip("/") == "/admin/login"):
            return self.get_response(request)
        key = "login-fail:" + request.META.get("REMOTE_ADDR", "?")
        if cache.get(key, 0) >= MAX_FAILURES:
            return HttpResponse(tr("login_locked"), status=429, content_type="text/plain; charset=utf-8")
        response = self.get_response(request)
        if response.status_code == 302:
            cache.delete(key)
        elif response.status_code == 200:
            cache.set(key, cache.get(key, 0) + 1, LOCK_SECONDS)
        return response
