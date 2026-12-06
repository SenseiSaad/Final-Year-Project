import os

import pytest

# Tests check behaviour, not the local embedding model, so vector search stays off unless a test turns it on.
os.environ["DOCUTRUST_EMBED_MODEL"] = ""

# Tests describe the private mode unless one turns the beta mode on itself (a developer's .env may select cloud).
os.environ["DOCUTRUST_AI_MODE"] = "private"


@pytest.fixture(autouse=True)
def _origin_secret_off(settings):
    """The .env that run.sh writes holds an origin secret for the containers, and Django reads it before this file
    loads. Tests call the API directly, so the check is off unless a test turns it on (see tests/test_deploy.py)."""
    settings.ORIGIN_SECRET = ""
