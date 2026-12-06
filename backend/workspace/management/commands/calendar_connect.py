"""Connect Google Calendar once, so meetings booked in chat appear in your calendar.

    python manage.py calendar_connect

Before running it, in Google Cloud Console (console.cloud.google.com):
  1. Create a project, then APIs & Services -> Library -> enable "Google Calendar API".
  2. OAuth consent screen: External, add your Gmail as a test user, then press "Publish app" (In production).
     Left in "Testing", Google expires the refresh token after 7 days.
  3. Credentials -> Create credentials -> OAuth client ID -> Application type "Desktop app".
  4. Put DOCUTRUST_GCAL_CLIENT_ID and DOCUTRUST_GCAL_CLIENT_SECRET in .env (or type them when asked).

This command opens Google's consent page, catches the answer on a local address (127.0.0.1), trades it for a
refresh token and writes DOCUTRUST_GCAL_REFRESH_TOKEN into .env. The token is never printed.
"""

import base64
import hashlib
import http.server
import json
import os
import secrets
import socket
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from getpass import getpass
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
SCOPE = "https://www.googleapis.com/auth/calendar.events"


def env_file():
    """The .env Django reads: backend/.env if present, else the repository's .env (created if missing)."""
    base = Path(settings.BASE_DIR)
    for candidate in (base / ".env", base.parent / ".env"):
        if candidate.exists():
            return candidate
    return base.parent / ".env"


def set_env_value(path, key, value):
    """Set KEY=value in a .env file, replacing an existing line or appending one. Keeps every other line."""
    lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    out, found = [], False
    for line in lines:
        if line.split("=", 1)[0].strip() == key:
            out.append(f"{key}={value}")
            found = True
        else:
            out.append(line)
    if not found:
        out.append(f"{key}={value}")
    path.write_text("\n".join(out) + "\n", encoding="utf-8")
    try:
        path.chmod(0o600)
    except OSError:
        pass


def free_port():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


class Command(BaseCommand):
    help = "Connect Google Calendar: sign in once in the browser and save a refresh token to .env."

    def add_arguments(self, parser):
        parser.add_argument("--no-browser", action="store_true", help="Only print the address to open.")

    def handle(self, *args, **options):
        target = env_file()
        client_id = os.environ.get("DOCUTRUST_GCAL_CLIENT_ID", "").strip() or input("OAuth client ID: ").strip()
        client_secret = os.environ.get("DOCUTRUST_GCAL_CLIENT_SECRET", "").strip() or getpass("OAuth client secret (hidden): ").strip()
        if not client_id or not client_secret:
            raise CommandError("Both the client ID and the client secret are needed (Google Cloud Console -> Credentials).")

        port = free_port()
        redirect = f"http://127.0.0.1:{port}/"
        state = secrets.token_urlsafe(24)
        verifier = secrets.token_urlsafe(64)
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
        url = AUTH_URL + "?" + urllib.parse.urlencode({
            "client_id": client_id, "redirect_uri": redirect, "response_type": "code", "scope": SCOPE,
            "access_type": "offline", "prompt": "consent", "state": state,
            "code_challenge": challenge, "code_challenge_method": "S256",
        })

        result = {}

        class Catch(http.server.BaseHTTPRequestHandler):
            def do_GET(self):  # noqa: N802 (name required by BaseHTTPRequestHandler)
                query = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
                result.update({k: v[0] for k, v in query.items()})
                ok = "code" in query and query.get("state", [""])[0] == state
                self.send_response(200)
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.end_headers()
                self.wfile.write(("Google Calendar connected. You can close this tab." if ok else "Something went wrong. Check the terminal.").encode())

            def log_message(self, *args):
                pass

        self.stdout.write("\nOpen this address, choose your Google account and allow Calendar access:\n\n  " + url + "\n")
        if not options["no_browser"]:
            webbrowser.open(url)
        with http.server.HTTPServer(("127.0.0.1", port), Catch) as server:
            server.timeout = 300
            server.handle_request()

        if result.get("error"):
            raise CommandError(f"Google refused: {result['error']}")
        if result.get("state") != state or not result.get("code"):
            raise CommandError("No answer from Google within 5 minutes, or the answer did not match. Run the command again.")

        form = urllib.parse.urlencode({
            "code": result["code"], "client_id": client_id, "client_secret": client_secret,
            "redirect_uri": redirect, "grant_type": "authorization_code", "code_verifier": verifier,
        }).encode()
        try:
            with urllib.request.urlopen(urllib.request.Request(TOKEN_URL, data=form, method="POST"), timeout=30) as response:
                tokens = json.loads(response.read())
        except urllib.error.HTTPError as exc:
            raise CommandError(f"Google did not issue a token ({exc.code}). Check the client ID and secret.") from None
        refresh = tokens.get("refresh_token")
        if not refresh:
            raise CommandError("Google sent no refresh token. Remove the app's access at myaccount.google.com/permissions and run this again.")

        set_env_value(target, "DOCUTRUST_GCAL_CLIENT_ID", client_id)
        set_env_value(target, "DOCUTRUST_GCAL_CLIENT_SECRET", client_secret)
        set_env_value(target, "DOCUTRUST_GCAL_REFRESH_TOKEN", refresh)
        self.stdout.write(self.style.SUCCESS(f"\nGoogle Calendar connected. Saved to {target} (the token is not shown)."))
        self.stdout.write("Restart the app (./run.sh) so it reads the new settings. On AWS, store the secret and the token with scripts/aws/set-secrets.sh.")
