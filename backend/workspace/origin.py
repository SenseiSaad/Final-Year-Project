"""Refuse requests that did not come through the CDN.

The server accepts traffic from any CloudFront distribution at the network level. A shared secret that only our
distribution adds closes that gap. With no secret configured (local development) the check is off.
"""

import hmac

from django.conf import settings
from django.http import HttpResponse

HEADER = "X-Origin-Verify"
OPEN_PATHS = ("/api/workspace/health/",)
# The Django dashboard is opened straight on the API host and has its own sign-in; its files are public assets
OPEN_PREFIXES = ("/admin/", "/static/")


class OriginGuardMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        secret = settings.ORIGIN_SECRET
        if secret and request.path not in OPEN_PATHS and not request.path.startswith(OPEN_PREFIXES):
            sent = request.headers.get(HEADER, "")
            if not hmac.compare_digest(sent.encode(), secret.encode()):
                return HttpResponse("Forbidden", status=403, content_type="text/plain")
        return self.get_response(request)
