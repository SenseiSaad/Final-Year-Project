"""Settings and behaviour that only matter when the server is deployed (Neon, AWS, behind proxies)."""

import threading

import pytest
from django.db import connection, connections
from django.test import RequestFactory, override_settings

from docutrust_site.settings import database_from_url
from workspace import authn
from workspace.audit import append_audit, verify_chain
from workspace.models import Workspace
from workspace.origin import OriginGuardMiddleware


def test_neon_url_becomes_django_settings():
    cfg = database_from_url("postgresql://owner:p%40ss@ep-cool-name-123456-pooler.eu-central-1.aws.neon.tech/neondb?sslmode=require&channel_binding=require")
    assert cfg["ENGINE"] == "django.db.backends.postgresql"
    assert (cfg["USER"], cfg["PASSWORD"], cfg["NAME"]) == ("owner", "p@ss", "neondb")
    assert cfg["HOST"].endswith("neon.tech")
    assert cfg["OPTIONS"]["sslmode"] == "require" and cfg["OPTIONS"]["channel_binding"] == "require"
    assert cfg["DISABLE_SERVER_SIDE_CURSORS"] is True  # the pooled endpoint cannot keep cursors
    assert int(cfg["OPTIONS"]["connect_timeout"]) >= 10  # a sleeping Neon database takes a moment to wake


def test_database_url_defaults_to_encrypted_connection():
    assert database_from_url("postgres://u:p@db.example.com:5432/app")["OPTIONS"]["sslmode"] == "require"


def test_only_postgres_urls_are_accepted():
    with pytest.raises(RuntimeError):
        database_from_url("mysql://u:p@h/db")


def request_with(**meta):
    return RequestFactory().get("/", **meta)


def test_client_ip_ignores_forwarded_header_without_trusted_proxies():
    request = request_with(HTTP_X_FORWARDED_FOR="6.6.6.6", REMOTE_ADDR="10.0.0.9")
    assert authn.client_ip(request) == "10.0.0.9"


@override_settings(TRUSTED_PROXY_HOPS=2)
def test_client_ip_counts_back_from_the_trusted_proxies():
    # Vercel saw 203.0.113.7; CloudFront added Vercel's address. A forged entry at the front changes nothing.
    request = request_with(HTTP_X_FORWARDED_FOR="6.6.6.6, 203.0.113.7, 76.76.21.21", REMOTE_ADDR="10.0.0.9")
    assert authn.client_ip(request) == "203.0.113.7"


@override_settings(TRUSTED_PROXY_HOPS=2)
def test_client_ip_falls_back_when_the_chain_is_too_short():
    assert authn.client_ip(request_with(HTTP_X_FORWARDED_FOR="203.0.113.7", REMOTE_ADDR="10.0.0.9")) == "10.0.0.9"


def run_guard(secret, header=None, path="/api/workspace/bootstrap/"):
    extra = {"HTTP_X_ORIGIN_VERIFY": header} if header is not None else {}
    with override_settings(ORIGIN_SECRET=secret):
        guard = OriginGuardMiddleware(lambda request: type("R", (), {"status_code": 200})())
        return guard(RequestFactory().get(path, **extra)).status_code


def test_origin_guard_is_off_without_a_secret():
    assert run_guard("") == 200


def test_origin_guard_blocks_requests_that_skipped_the_cdn():
    assert run_guard("s3cret") == 403
    assert run_guard("s3cret", "wrong") == 403
    assert run_guard("s3cret", "s3cret") == 200


def test_origin_guard_leaves_the_health_check_open():
    assert run_guard("s3cret", path="/api/workspace/health/") == 200


@pytest.mark.django_db(transaction=True)
@pytest.mark.skipif(connection.vendor != "postgresql", reason="the advisory lock only exists on Postgres; SQLite serialises writers itself")
def test_parallel_writers_never_share_an_audit_sequence():
    workspace = Workspace.objects.create(name="Zz Concurrency")
    errors = []

    def writer(n):
        try:
            for i in range(8):
                append_audit(None, "test.parallel", object_id=f"{n}-{i}", workspace_id=workspace.id)
        except Exception as exc:  # noqa: BLE001 - the test reports any failure
            errors.append(repr(exc))
        finally:
            connections.close_all()

    threads = [threading.Thread(target=writer, args=(n,)) for n in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert errors == []
    valid, checked, bad, _ = verify_chain(workspace.id)
    assert valid and checked == 64 and bad is None


@override_settings(ORIGIN_SECRET="s3cret", TRUSTED_PROXY_HOPS=0)
def test_client_ip_comes_from_the_website_proxy_only_when_it_proves_itself():
    proven = request_with(HTTP_X_ORIGIN_VERIFY="s3cret", HTTP_X_CLIENT_IP="203.0.113.7", REMOTE_ADDR="10.0.0.9")
    forged = request_with(HTTP_X_ORIGIN_VERIFY="wrong", HTTP_X_CLIENT_IP="203.0.113.7", REMOTE_ADDR="10.0.0.9")
    assert authn.client_ip(proven) == "203.0.113.7"
    assert authn.client_ip(forged) == "10.0.0.9"


@pytest.mark.django_db
def test_database_storage_round_trip_and_unique_names():
    from django.core.files.base import ContentFile

    from workspace.dbstorage import DatabaseStorage

    storage = DatabaseStorage()
    first = storage.save("documents/policy.txt", ContentFile(b"hello vault"))
    second = storage.save("documents/policy.txt", ContentFile(b"another"))
    assert first == "documents/policy.txt" and second != first  # a taken name is never overwritten
    assert storage.exists(first) and storage.size(first) == 11
    with storage.open(first) as handle:
        assert handle.read() == b"hello vault"
    storage.delete(first)
    assert not storage.exists(first) and storage.exists(second)


def test_device_label_is_short_and_plain():
    from workspace.audit import describe_device

    chrome_win = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36"
    safari_ios = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
    assert describe_device(chrome_win) == "Chrome on Windows"
    assert describe_device(safari_ios) == "Safari on iOS"
    assert describe_device("") == "Unknown device"
    assert describe_device("python-urllib/3.12") == "python-urllib/3.12"


@pytest.mark.django_db
def test_audit_events_record_where_the_request_came_from():
    from django.test import Client

    from workspace.models import AuditEvent

    client = Client(REMOTE_ADDR="203.0.113.50", HTTP_USER_AGENT="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 Version/17.0 Safari/605.1.15")
    response = client.post(
        "/api/workspace/auth/signup/",
        {"username": "where-test", "password": "Where-Test-1234", "display_name": "Where Test", "account_type": "solo"},
        content_type="application/json", HTTP_X_REQUESTED_WITH="docutrust",
    )
    assert response.status_code == 201
    event = AuditEvent.objects.filter(event_type="auth.signup").latest("sequence")
    assert event.details["ip"] == "203.0.113.50" and event.details["device"] == "Safari on macOS"
    from workspace.audit import verify_chain

    assert verify_chain(event.workspace_id)[0] is True


@pytest.mark.django_db
def test_admin_dashboard_opens_without_the_origin_secret_and_shows_counts(settings, client):
    from accounts.models import User

    settings.ORIGIN_SECRET = "s3cret-for-test"
    assert client.get("/api/workspace/bootstrap/").status_code == 403
    assert client.get("/admin/login/").status_code == 200
    User.objects.create_superuser("dash-admin", "dash@example.com", "Dash-Admin-Test-1")
    assert client.login(username="dash-admin", password="Dash-Admin-Test-1")
    page = client.get("/admin/")
    assert page.status_code == 200 and b"Workspaces" in page.content and b"Cloud AI sends today" in page.content
    assert client.get("/admin/workspace/workspace/").status_code == 200


@pytest.mark.django_db
def test_admin_can_wipe_a_workspace_and_its_accounts(client):
    from django.test import Client

    from accounts.models import User

    visitor = Client()
    payload = {"username": "wipe-me", "password": "Wipe-Me-Test-1234", "display_name": "Wipe Me", "account_type": "solo"}
    assert visitor.post("/api/workspace/auth/signup/", payload, content_type="application/json", HTTP_X_REQUESTED_WITH="docutrust").status_code == 201
    workspace = Workspace.objects.get(memberships__user__username="wipe-me@solo.vercel.app")
    User.objects.create_superuser("wiper", "wiper@example.com", "Wiper-Admin-Test-1")
    assert client.login(username="wiper", password="Wiper-Admin-Test-1")
    url = f"/admin/workspace/workspace/{workspace.pk}/delete/"
    assert client.get(url).status_code == 200
    assert client.post(url, {"post": "yes"}).status_code == 302
    assert not Workspace.objects.filter(pk=workspace.pk).exists()
    assert not User.objects.filter(username="wipe-me@solo.vercel.app").exists()
