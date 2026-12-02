"""A personal (solo) account has no team features; an organization account keeps them."""
import pytest
from django.test import Client

HEADERS = {"HTTP_X_REQUESTED_WITH": "docutrust"}
TEAM_URLS = ["/api/workspace/rooms/", "/api/workspace/announcements/", "/api/workspace/attendance/", "/api/workspace/invites/"]


def sign_up(kind, email):
    client = Client()
    payload = {"username": email.split("@")[0], "password": "Kind-Test-1234", "display_name": "Kind Test", "account_type": kind}
    if kind == "organization":
        payload.update(workspace_name="Kind Test Co", designation="Founder", company_slug="kind-test-co")
    response = client.post("/api/workspace/auth/signup/", payload, content_type="application/json", **HEADERS)
    assert response.status_code == 201, response.content
    return client


@pytest.mark.django_db
def test_solo_account_cannot_use_team_features():
    client = sign_up("solo", "solo-kind@example.com")
    for url in TEAM_URLS:
        assert client.get(url, **HEADERS).status_code == 404, url
    assert client.post("/api/workspace/rooms/", {"name": "x"}, content_type="application/json", **HEADERS).status_code == 404
    assert client.post("/api/workspace/members/", {"username": "abc-user"}, content_type="application/json", **HEADERS).status_code == 404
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


@pytest.mark.django_db
def test_typing_shows_to_others_not_to_yourself():
    owner = sign_up("organization", "typing-owner@example.com")
    made = owner.post("/api/workspace/members/", {"username": "typing-mate", "role": "member", "display_name": "Mate Typist"}, content_type="application/json", **HEADERS)
    assert made.status_code == 201, made.content
    mate = Client()
    login = mate.post("/api/workspace/auth/login/", {"username": "typing-mate@kind-test-co", "password": made.json()["temp_password"]}, content_type="application/json", **HEADERS)
    assert login.status_code == 200
    temp = made.json()["temp_password"]
    changed = mate.post("/api/workspace/auth/change-password/", {"current": temp, "password": "Typing-Mate-1234"}, content_type="application/json", **HEADERS)
    assert changed.status_code == 200, changed.content
    room = owner.get("/api/workspace/rooms/", **HEADERS).json()["rooms"][0]["id"]
    assert mate.post(f"/api/workspace/rooms/{room}/typing/", {}, content_type="application/json", **HEADERS).status_code == 200
    assert owner.get(f"/api/workspace/rooms/{room}/messages/", **HEADERS).json()["typing"] == ["Mate Typist"]
    assert mate.get(f"/api/workspace/rooms/{room}/messages/", **HEADERS).json()["typing"] == []
