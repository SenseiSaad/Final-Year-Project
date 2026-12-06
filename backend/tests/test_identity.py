"""Everyone signs in as username@company.vercel.app."""
import pytest
from django.test import Client

HEADERS = {"HTTP_X_REQUESTED_WITH": "docutrust"}
PASSWORD = "Identity-Test-1234"


def post(client, url, data):
    return client.post(url, data, content_type="application/json", **HEADERS)


def org(username="boss", name="Acme Traders", slug=None, designation="Founder"):
    client = Client()
    payload = {"username": username, "password": PASSWORD, "display_name": "Boss", "account_type": "organization", "workspace_name": name, "designation": designation}
    if slug:
        payload["company_slug"] = slug
    return client, post(client, "/api/workspace/auth/signup/", payload)


@pytest.mark.django_db
def test_organization_signup_builds_the_name_and_login_accepts_both_spellings():
    client, response = org()
    assert response.status_code == 201
    data = response.json()
    assert data["user"]["login"] == "boss@acme-traders.vercel.app" and data["workspace"]["domain"] == "acme-traders.vercel.app"
    assert client.get("/api/workspace/bootstrap/", **HEADERS).json()["workspace"]["domain"] == "acme-traders.vercel.app"
    for typed in ("boss@acme-traders", "boss@acme-traders.vercel.app", "  BOSS@Acme-Traders  "):
        assert post(Client(), "/api/workspace/auth/login/", {"username": typed, "password": PASSWORD}).status_code == 200, typed
    bad = post(Client(), "/api/workspace/auth/login/", {"username": "boss@acme-traders", "password": "nope-nope-1234"})
    unknown = post(Client(), "/api/workspace/auth/login/", {"username": "ghost@acme-traders", "password": "nope-nope-1234"})
    assert bad.status_code == unknown.status_code == 401 and bad.json() == unknown.json()
    assert post(Client(), "/api/workspace/auth/login/", {"username": "boss", "password": PASSWORD}).status_code == 401


@pytest.mark.django_db
def test_company_address_and_usernames_are_unique_and_validated():
    assert org()[1].status_code == 201
    assert org("other", "Acme Traders", "acme-traders")[1].status_code == 409  # typed company address that is taken
    auto = org("other", "Acme Traders")[1]  # left empty: one is made from the name and numbered
    assert auto.status_code == 201 and auto.json()["workspace"]["domain"] == "acme-traders-2.vercel.app"
    assert org("boss", "Acme Two", "acme-two")[1].status_code == 201  # same handle, different company
    for slug in ("solo", "admin", "ab", "Has Space", "-bad", "a--b"):
        assert org("x" + "yz", "Name", slug)[1].status_code == 400, slug
    for handle in ("ab", "bad name", "-lead", "end-", "a..b", "x@y"):
        assert org(handle, "Fresh Co", "fresh-co")[1].status_code == 400, handle
    assert post(Client(), "/api/workspace/auth/signup/", {"password": PASSWORD, "display_name": "N", "account_type": "solo"}).status_code == 400


@pytest.mark.django_db
def test_solo_accounts_use_the_solo_domain():
    first = post(Client(), "/api/workspace/auth/signup/", {"username": "freelancer", "password": PASSWORD, "display_name": "Free Lancer", "account_type": "solo"})
    assert first.status_code == 201 and first.json()["user"]["login"] == "freelancer@solo.vercel.app"
    again = post(Client(), "/api/workspace/auth/signup/", {"username": "freelancer", "password": PASSWORD, "display_name": "Other", "account_type": "solo"})
    assert again.status_code == 409 and "freelancer2" in again.json()["error"]
    assert post(Client(), "/api/workspace/auth/login/", {"username": "freelancer@solo", "password": PASSWORD}).status_code == 200


@pytest.mark.django_db
def test_invited_and_created_people_get_the_company_domain():
    owner, response = org()
    assert response.status_code == 201
    invite = post(owner, "/api/workspace/invites/", {"username": "ayesha", "role": "member"})
    assert invite.status_code == 201 and invite.json()["invite"]["username"] == "ayesha@acme-traders.vercel.app"
    assert post(owner, "/api/workspace/invites/", {"email": "someone@example.com", "role": "member"}).status_code == 400  # a username is required
    created = post(owner, "/api/workspace/members/", {"username": "bilal", "role": "member", "display_name": "Bilal"})
    assert created.status_code == 201 and created.json()["member"]["email"] == "bilal@acme-traders.vercel.app"
    assert post(owner, "/api/workspace/members/", {"username": "bilal", "role": "member", "display_name": "Again"}).status_code == 409
    assert post(Client(), "/api/workspace/auth/login/", {"username": "bilal@acme-traders", "password": created.json()["temp_password"]}).status_code == 200


@pytest.mark.django_db
def test_invite_acceptance_signs_in_with_the_chosen_name():
    owner, _ = org()
    first = post(owner, "/api/workspace/invites/", {"username": "sara", "role": "member"}).json()
    token = first["invite_url"].split("token=")[1]
    accepted = post(Client(), "/api/workspace/auth/accept-invite/", {"token": token, "display_name": "Sara", "password": PASSWORD})
    assert accepted.status_code == 201 and accepted.json()["user"]["login"] == "sara@acme-traders.vercel.app"
    assert post(owner, "/api/workspace/invites/", {"username": "sara", "role": "member"}).status_code == 409
    assert post(Client(), "/api/workspace/auth/login/", {"username": "sara@acme-traders", "password": PASSWORD}).status_code == 200


def test_sign_in_names_are_not_mailboxes():
    from workspace import identity

    assert not identity.deliverable("ayesha@northwind.vercel.app")
    assert not identity.deliverable("")
    assert identity.deliverable("ayesha@northwind.pk")
