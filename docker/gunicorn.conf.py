"""gunicorn settings. Threads, not async: answers stream while a model works, and each request holds a thread."""

import os

bind = f"0.0.0.0:{os.environ.get('PORT', '8000')}"
worker_class = "gthread"
workers = int(os.environ.get("WEB_CONCURRENCY", "2"))
threads = int(os.environ.get("GUNICORN_THREADS", "4"))
# A slow model can keep an answer open for a while; the worker heartbeat is separate from request time
timeout = 120
graceful_timeout = 30
keepalive = 75  # longer than the CDN's idle timeout so it never reuses a closed connection
# The control socket wants a writable home directory; the container user has none, and nothing here uses it
control_socket_disable = True
accesslog = "-"
errorlog = "-"
max_requests = 2000
max_requests_jitter = 200
