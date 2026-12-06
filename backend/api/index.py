"""Vercel entry point: serves the whole Django project (API, admin) as one Python function."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "docutrust_site.settings")

from docutrust_site.wsgi import application  # noqa: E402

app = application
