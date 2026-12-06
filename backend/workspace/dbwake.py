"""Open the database connection up front, patiently.

A free Neon database suspends when idle and takes a few seconds to wake, and a function that has just started has no
connection yet. Opening the connection here, with a few tries, turns "the first request after a quiet hour fails with
500" into "the first request takes a few seconds longer". If it still cannot connect, the person gets a clear 503
asking them to try again instead of a bare 500.
"""

import time

from django.db import OperationalError, connection
from django.http import JsonResponse

TRIES = 3
PAUSE = 2.0  # seconds between tries
SKIP = ("/api/workspace/health/", "/static/")


class DatabaseWakeMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if not request.path.startswith(SKIP) and connection.vendor == "postgresql":
            for attempt in range(TRIES):
                try:
                    connection.ensure_connection()
                    break
                except OperationalError:
                    connection.close()
                    if attempt == TRIES - 1:
                        return JsonResponse({"error": "The database is starting up. Wait a few seconds and try again."}, status=503)
                    time.sleep(PAUSE)
        return self.get_response(request)
