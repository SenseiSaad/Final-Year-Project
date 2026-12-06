"""Shows what an employee gets when they ask the assistant for an email, a form and a meeting.

    python manage.py request_demo            # model choice from .env
    python manage.py request_demo --cloud    # Gemini writes the wording (needs DOCUTRUST_GEMINI_API_KEY)

Creates a throw-away company (tagged zz_demo_), gives an employee a full profile, asks the chat three things,
downloads the leave application as a Word file, and captures the meeting confirmation emails instead of sending
them. Prints every answer, checks that the profile was filled in, then deletes everything it made.
"""

import io
import json
import os
import time

from django.conf import settings
from django.core import mail
from django.core.cache import cache
from django.core.management.base import BaseCommand
from django.test import Client
from django.test.utils import override_settings

from workspace.management.commands.e2e_check import API, H, Run
from workspace.models import Workspace
from workspace.provisioning import purge_workspace

TAG = "zz_demo_"
PW = "Zz-Demo-Pass-7731"
EMPLOYEE = {
    "display_name": "Bilal Ahmed", "designation": "Accounts Officer", "employee_id": "NW-0142",
    "phone": "0301-7654321", "email": "bilal.ahmed@example.com", "address": "House 12, Street 4, DHA Phase 5, Lahore",
}
OWNER = {"display_name": "Ayesha Khan", "designation": "Head of Operations", "email": "ayesha.khan@example.com"}
REQUESTS = [
    ("email", "Write an email to the IT manager asking for a replacement laptop, because mine keeps shutting down during client calls"),
    ("form", "I need sick leave from 9 December to 11 December because of a high fever"),
    ("meeting", "Schedule a meeting with Ayesha tomorrow at 3pm about the quarterly budget"),
]


class Command(BaseCommand):
    help = "Ask the assistant for an email, a leave form and a meeting as a sample employee, and print the results."

    def add_arguments(self, parser):
        parser.add_argument("--cloud", action="store_true", help="Use the cloud mode for this run, so Gemini writes the wording.")

    def handle(self, *args, **options):
        if options["cloud"]:
            os.environ["DOCUTRUST_AI_MODE"] = "cloud"
        cache.clear()
        mail.outbox = []  # the capturing mail backend appends here
        run = Run()
        try:
            with override_settings(
                ALLOWED_HOSTS=list(settings.ALLOWED_HOSTS) + ["testserver"],
                EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",  # capture, never send
                ORIGIN_SECRET="",  # in-process calls skip the website proxy, so the origin secret does not apply
            ):
                self.steps(run)
        finally:
            for workspace in Workspace.objects.filter(name__startswith=TAG):
                purge_workspace(workspace)
            cache.clear()
        left = Workspace.objects.filter(name__startswith=TAG).count()
        run.check("cleanup", "sample company deleted", left == 0, f"{left} left")
        self.section("Checks")
        for _area, name, ok, note in run.rows:
            self.stdout.write(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f"  ({note})" if note else ""))
        failed = sum(1 for row in run.rows if not row[2])
        self.stdout.write(f"\n  {len(run.rows) - failed}/{len(run.rows)} passed")
        if failed:
            raise SystemExit(1)

    def section(self, title):
        self.stdout.write("\n" + "=" * 100 + f"\n  {title}\n" + "=" * 100)

    def steps(self, run):
        ck, call = run.check, run.call
        from workspace import providers

        # ---- a company, a department and an employee with a full profile
        owner = Client()
        s, _ = call(owner, "post", "auth/signup/", {
            "username": "ayesha", "password": PW, "display_name": OWNER["display_name"], "workspace_name": TAG + "Northwind Traders",
            "account_type": "organization", "company_slug": "zzdemo-northwind", "designation": OWNER["designation"],
        })
        ck("setup", "company signed up", s == 201, s)
        call(owner, "patch", "account/", OWNER)
        call(owner, "patch", "forms/letterhead/", {"name": "Northwind Traders", "address": "12 Mall Road, Lahore", "footer": "northwind.example"})
        s, d = call(owner, "post", "departments/", {"name": "Finance"})
        department = d.get("department", {}).get("id")
        s, roles = call(owner, "get", "roles/")
        member_role = {r["name"]: r["code"] for r in roles.get("roles", [])}.get("Member")
        s, d = call(owner, "post", "members/", {"username": "bilal", "role": member_role, "department_id": department, "display_name": EMPLOYEE["display_name"]})
        login, temp = d.get("member", {}).get("email", ""), d.get("temp_password", "")
        ck("setup", "employee created", s == 201, login)
        emp = Client()
        s, _ = call(emp, "post", "auth/login/", {"username": login, "password": temp})
        ck("setup", "employee signed in", s == 200, s)
        s, _ = call(emp, "post", "auth/change-password/", {"current": temp, "password": PW})  # first sign-in sets a password
        ck("setup", "employee set a password", s == 200, s)
        s, d = call(emp, "patch", "account/", EMPLOYEE)
        profile = d.get("account", {})
        ck("setup", "employee profile saved", s == 200 and profile.get("employee_id") == EMPLOYEE["employee_id"], s)

        self.section("Profile the assistant fills in (Account page)")
        for key in ("display_name", "designation", "department", "employee_id", "phone", "email", "address"):
            self.stdout.write(f"  {key:<13} {profile.get(key, '')}")
        self.stdout.write(f"  {'company':<13} Northwind Traders")
        self.stdout.write(f"  {'AI mode':<13} {providers.ai_mode()}")

        s, d = call(emp, "post", "chats/", {})
        thread = d.get("thread", {}).get("id")
        drafts = {}
        for kind, question in REQUESTS:
            started = time.perf_counter()
            s, d = call(emp, "post", f"chats/{thread}/messages/", {"question": question})
            took = time.perf_counter() - started
            reply = (d.get("messages") or [{}])[-1] if isinstance(d, dict) else {}
            text = reply.get("content", "") if s == 200 else (d.get("error", "") if isinstance(d, dict) else str(s))
            drafts[kind] = text
            wrote = f"{reply.get('provider')}/{reply.get('model')}" if reply.get("provider") else "fixed layout, no model needed"
            self.section(f'{kind.upper()}: "{question}"')
            self.stdout.write(f"  [{reply.get('draft_title') or 'reply'} | wording: {wrote} | {took:.1f}s]\n")
            self.stdout.write("\n".join("  " + line for line in text.splitlines()))
            ck(kind, "answered", s == 200 and text, s)

        email, form, meeting = drafts["email"], drafts["form"], drafts["meeting"]
        ck("email", "signed with the employee's name", EMPLOYEE["display_name"] in email)
        ck("email", "designation and phone filled in", EMPLOYEE["designation"] in email and EMPLOYEE["phone"] in email)
        ck("email", "company filled in", "Northwind Traders" in email)
        ck("email", "addressed to the IT manager", "IT" in email.split("\n")[0] or "IT manager" in email.lower())
        ck("form", "name, ID and department filled in", all(v in form for v in (EMPLOYEE["display_name"], EMPLOYEE["employee_id"], "Finance")))
        ck("form", "dates and leave type from the request", "9 December" in form and "11 December" in form and "sick" in form.lower())
        ck("form", "no blank lines left", "________" not in form, f"{form.count('________')} blanks")

        # ---- the leave application as a Word file, with the company letterhead
        r = emp.post(API + "forms/docx/", data=json.dumps({"text": form, "title": "Leave application", "letterhead": True}),
                     content_type="application/json", **H)
        ok = r.status_code == 200 and r.content[:2] == b"PK"
        ck("form", "Word file downloads", ok, f"{len(r.content):,} bytes")
        if ok:
            from docx import Document

            paragraphs = [p.text for p in Document(io.BytesIO(r.content)).paragraphs if p.text.strip()]
            self.section(f"Leave application as Word (.docx, {len(r.content):,} bytes): first lines")
            self.stdout.write("\n".join("  " + line for line in paragraphs[:8]))
            ck("form", "letterhead on the Word file", paragraphs and paragraphs[0] == "Northwind Traders")

        # ---- meeting confirmations, captured by the test mail backend
        self.section(f"Meeting confirmation emails captured ({len(mail.outbox)}), not sent")
        for message in mail.outbox:
            self.stdout.write(f"  To: {', '.join(message.to)}\n  Subject: {message.subject}\n")
            self.stdout.write("\n".join("    " + line for line in message.body.splitlines()) + "\n")
        recipients = {a for m in mail.outbox for a in m.to}
        ck("meeting", "meeting scheduled", "Meeting scheduled" in meeting)
        ck("meeting", "both people emailed", {EMPLOYEE["email"], OWNER["email"]} <= recipients, ", ".join(sorted(recipients)))
