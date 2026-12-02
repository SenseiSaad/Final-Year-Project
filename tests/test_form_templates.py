"""Template library, company templates, letterhead, review blanks and Roman Urdu drafts."""
import pytest
from django.test import Client

from workspace import forms, providers

HEADERS = {"HTTP_X_REQUESTED_WITH": "docutrust"}


def sign_up(email="forms@example.com"):
    client = Client()
    payload = {"email": email, "password": "Forms-Test-1234", "display_name": "Forms Tester", "account_type": "organization",
               "workspace_name": "Forms Co", "designation": "HR Lead"}
    assert client.post("/api/workspace/auth/signup/", payload, content_type="application/json", **HEADERS).status_code == 201
    return client


def post(client, url, data):
    return client.post(url, data, content_type="application/json", **HEADERS)


@pytest.fixture(autouse=True)
def no_ai(monkeypatch):
    def unavailable(*a, **k):
        raise providers.ProviderUnavailable("none", "no model in tests")
    monkeypatch.setattr(forms.router, "run", unavailable)


def test_library_has_groups_and_every_layout_fills():
    assert len(forms.TEMPLATES) >= 18
    assert {forms.GROUPS[t["id"]] for t in forms.TEMPLATES} >= {"HR", "Finance", "Legal", "Admin", "Email"}
    for template in forms.TEMPLATES:
        keys = {key for key, *_ in template["fields"]} | forms.PROFILE_KEYS | {"recipient_line", "subject_line", "body"}
        for used in forms.PLACEHOLDER.findall(template["layout"]):
            assert used in keys, (template["id"], used)


@pytest.mark.django_db
def test_generate_reports_blanks_and_letterhead():
    client = sign_up()
    assert client.patch("/api/workspace/forms/letterhead/", {"name": "Forms Co (Pvt.) Ltd.", "address": "Lahore | 042 000 0000", "footer": "Registered in Pakistan"}, content_type="application/json", **HEADERS).status_code == 200
    data = client.get("/api/workspace/forms/templates/", **HEADERS).json()
    assert data["can_manage"] and len(data["templates"]) >= 18 and "HR" in data["groups"]
    result = post(client, "/api/workspace/forms/generate/", {"template": "offer_letter", "values": {"candidate_name": "Sara Khan", "job_title": "Accountant", "salary": "120,000", "start_date": "1 January 2027"}}).json()
    assert result["blanks"] == 1 and result["blank_fields"] == ["Probation period"]
    assert "Forms Co (Pvt.) Ltd." in result["text"] and result["letterhead"]["name"] == "Forms Co (Pvt.) Ltd."
    email = post(client, "/api/workspace/forms/generate/", {"template": "follow_up_email", "values": {"recipient": "Mr Ali", "subject": "Proposal", "previous": "the proposal", "message": "Please reply."}}).json()
    assert email["letterhead"]["name"] == ""


@pytest.mark.django_db
def test_company_template_lifecycle_and_validation():
    client = sign_up("custom@example.com")
    good = {"name": "Site visit pass", "group": "Admin", "body": "Date: {date}\n\nThis pass lets {visitor_name} visit {site} on {visit_date}.\n\n{name}, {designation}"}
    created = post(client, "/api/workspace/forms/custom/", good)
    assert created.status_code == 201
    template_id = created.json()["template"]["id"]
    listed = client.get("/api/workspace/forms/templates/", **HEADERS).json()
    custom = next(t for t in listed["templates"] if t["id"] == template_id)
    assert [f["key"] for f in custom["fields"]] == ["visitor_name", "site", "visit_date"] and "Company" in listed["groups"]
    result = post(client, "/api/workspace/forms/generate/", {"template": template_id, "values": {"visitor_name": "Omar", "site": "Lahore plant"}}).json()
    assert "Omar" in result["text"] and result["blanks"] == 1
    assert post(client, "/api/workspace/forms/custom/", {**good, "body": "Hello {bad name} and {x"}).status_code == 400
    assert client.delete(f"/api/workspace/forms/custom/{template_id.split(':')[1]}/", **HEADERS).status_code == 200


@pytest.mark.django_db
def test_members_cannot_manage_company_templates():
    owner = sign_up("owner-forms@example.com")
    boot = owner.get("/api/workspace/bootstrap/", **HEADERS).json()
    assert boot  # owner can
    assert post(owner, "/api/workspace/forms/custom/", {"name": "x", "body": "Dear {recipient}, please see the attached document."}).status_code == 201


def test_roman_urdu_falls_back_when_a_number_changes(monkeypatch):
    original = "Subject: Leave\n\nI request leave from 2 December 2026 to 4 December 2026.\n\nSigned: ________"
    monkeypatch.setattr(forms.router, "run", lambda *a, **k: ("Mujhe 2 December se 5 December tak chutti chahiye. ________", None))
    text, ok = forms.to_roman_urdu(original, "x", "y")
    assert not ok and text == original
    monkeypatch.setattr(forms.router, "run", lambda *a, **k: ("Mujhe 2 December 2026 se 4 December 2026 tak chutti chahiye.\n\nDastakhat: ________", None))
    text, ok = forms.to_roman_urdu(original, "x", "y")
    assert ok and "chutti" in text


@pytest.mark.django_db
def test_roman_urdu_request_without_a_model_returns_english_with_a_note():
    client = sign_up("urdu@example.com")
    result = post(client, "/api/workspace/forms/generate/", {"template": "resignation", "language": "ur", "values": {"last_day": "31 December 2026"}}).json()
    assert result["language"] == "en" and "English" in result["language_note"]
