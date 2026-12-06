"""A database that is slow to wake costs a few seconds, not a 500."""
import pytest
from django.db import OperationalError
from django.test import Client

from workspace import dbwake


@pytest.fixture(autouse=True)
def quick(monkeypatch):
    monkeypatch.setattr(dbwake, "PAUSE", 0)
    monkeypatch.setattr(dbwake.connection, "vendor", "postgresql", raising=False)


@pytest.mark.django_db
def test_a_connection_that_fails_twice_then_works_is_retried(monkeypatch):
    calls = {"n": 0}

    def flaky():
        calls["n"] += 1
        if calls["n"] < 3:
            raise OperationalError("connection refused")

    monkeypatch.setattr(dbwake.connection, "ensure_connection", flaky)
    assert Client().get("/api/workspace/bootstrap/").status_code in (200, 401)
    assert calls["n"] == 3


@pytest.mark.django_db
def test_a_database_that_never_answers_gives_a_clear_503(monkeypatch):
    def down():
        raise OperationalError("password authentication failed")

    monkeypatch.setattr(dbwake.connection, "ensure_connection", down)
    response = Client().get("/api/workspace/bootstrap/")
    assert response.status_code == 503 and "starting up" in response.json()["error"]
    assert Client().get("/api/workspace/health/").status_code == 200
