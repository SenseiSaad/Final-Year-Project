"""A personal (solo) account has no team features; an organization account keeps them."""
import pytest
from django.test import Client

HEADERS = {"HTTP_X_REQUESTED_WITH": "docutrust"}
TEAM_URLS = ["/api/workspace/rooms/", "/api/workspace/announcements/", "/api/workspace/attendance/", "/api/workspace/invites/"]


def sign_up(kind, email):
    client = Client()
    payload = {"email": email, "password": "Kind-Test-1234", "display_name": "Kind Test", "account_type": kind}
    if kind == "organization":
        payload.update(workspace_name="Kind Test Co", designation="Founder")
    response = client.post("/api/workspace/auth/signup/", payload, content_type="application/json", **HEADERS)
    assert response.status_code == 201, response.content
    return client


@pytest.mark.django_db
def test_solo_account_cannot_use_team_features():
    client = sign_up("solo", "solo-kind@example.com")
    for url in TEAM_URLS:
        assert client.get(url, **HEADERS).status_code == 404, url
    assert client.post("/api/workspace/rooms/", {"name": "x"}, content_type="application/json", **HEADERS).status_code == 404
    assert client.post("/api/workspace/members/", {"email": "a@b.co"}, content_type="application/json", **HEADERS).status_code == 404
    boot = client.get("/api/workspace/bootstrap/", **HEADERS).json()
    assert boot["workspace"]["kind"] == "solo"
    # What a solo account does use still works
    assert client.get("/api/workspace/documents/", **HEADERS).status_code == 200
    assert client.get("/api/workspace/notes/", **HEADERS).status_code == 200


@pytest.mark.django_db
def test_organization_account_keeps_team_features():
    client = sign_up("organization", "org-kind@example.com")
    for url in TEAM_URLS:
        assert client.get(url, **HEADERS).status_code == 200, url
    assert client.get("/api/workspace/bootstrap/", **HEADERS).json()["workspace"]["kind"] == "organization"
