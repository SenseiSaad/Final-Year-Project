"""Create a demo company with seven people, let each of them work, and check what the Owner can see and control.

    python manage.py seed_demo_company            # create "Northwind Logistics" (replaces an earlier copy)
    python manage.py seed_demo_company --remove   # delete it again

Everything goes through the real HTTP API (Django's test client), so the audit log, permissions, moderation and the meeting
assistant behave exactly as they do in the browser. The addresses and browsers recorded in the audit log are simulated
(documentation address ranges), and the people and documents are invented. Sign-in details are written to
data/demo_northwind_logins.md, never to the terminal.
"""

import io
import json
import secrets
from pathlib import Path

from django.conf import settings
from django.core import mail
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management.base import BaseCommand
from django.test import Client, override_settings

from workspace.audit import verify_chain
from workspace.models import AuditEvent, Meeting, Membership, Workspace, WorkspaceDocument
from workspace.provisioning import purge_workspace

COMPANY = "Northwind Logistics"
API = "/api/workspace/"
H = {"HTTP_X_REQUESTED_WITH": "docutrust"}
DOMAIN = "northwind.vercel.app"

WORDS = ["cedar", "lantern", "harbor", "falcon", "maple", "copper", "willow", "ember", "summit", "meadow", "river", "orchid", "granite", "violet", "anchor", "pebble"]

CHROME_WIN = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
EDGE_WIN = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36 Edg/131.0"
SAFARI_MAC = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Safari/605.1.15"
SAFARI_IOS = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Mobile/15E148 Safari/604.1"
FIREFOX_LINUX = "Mozilla/5.0 (X11; Linux x86_64; rv:128.0) Gecko/20100101 Firefox/128.0"
CHROME_ANDROID = "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Mobile Safari/537.36"

# key: name, role code, department, ip, browser, what this person does
PEOPLE = {
    "amina": ("Amina Rahman", "owner", None, "203.0.113.10", CHROME_WIN, "Chief Executive Officer. Sees everything and controls access."),
    "bilal": ("Bilal Khan", "admin", "Operations", "203.0.113.11", EDGE_WIN, "Head of IT and Operations. Runs the workspace day to day."),
    "sara": ("Sara Tariq", "manager", "People", "203.0.113.12", SAFARI_MAC, "People manager. Sees the People department and its documents."),
    "omar": ("Omar Farooq", "manager", "Finance", "203.0.113.13", CHROME_WIN, "Finance manager. Sees the Finance department and its documents."),
    "hina": ("Hina Malik", "member", "Engineering", "198.51.100.23", FIREFOX_LINUX, "Engineer, works remotely. Sees company-wide and Engineering documents."),
    "zain": ("Zain Ahmed", "member", "Sales", "198.51.100.77", SAFARI_IOS, "Sales executive, mostly on mobile. Sees company-wide and Sales documents."),
    "imran": ("Imran Siddiqui", "viewer", "Operations", "192.0.2.45", CHROME_ANDROID, "Warehouse contractor. Read-only: can ask questions, cannot upload or post."),
}
JOIN_BY_INVITE = {"bilal", "sara"}  # the rest are created by an administrator with a temporary password

DOCS = {
    "handbook": ("Employee handbook", "md", """# Northwind Logistics employee handbook

Office hours are 9:00 to 17:30, Monday to Friday. Core hours, when everyone should be reachable, are 10:00 to 16:00.
New joiners have a probation period of 3 months. The dress code is smart casual, and safety footwear is required in the warehouse.
Public holidays follow the federal calendar. The head office is closed from 25 December to 1 January.
Lunch is from 13:00 to 14:00. Visitors must sign in at reception and wear a badge at all times.
"""),
    "leave": ("Annual leave policy", "docx", """Annual leave policy

Every full-time employee receives 20 days of annual leave each calendar year, and 10 days of paid sick leave.
Up to 5 unused days of annual leave may be carried over to the next year, and they expire on 31 March.
Leave longer than 3 days needs written approval from your manager at least two weeks ahead.
Maternity leave is 90 days. Paternity leave is 7 days. Unpaid leave of up to 30 days needs the approval of the Chief Executive Officer.
Sick leave of more than 2 days needs a medical certificate.
"""),
    "itsec": ("IT security policy", "md", """# IT security policy

Passwords must be at least 14 characters long and are changed every 180 days. Multi-factor authentication is required for every administrator account.
A lost or stolen laptop must be reported to IT within 1 hour. USB storage devices are not allowed on company computers.
Report a suspected security incident to the IT hotline on extension 4444, day or night.
Company files may only be shared with outside parties through the approved sharing tool.
"""),
    "safety": ("Warehouse safety checklist", "txt", """Warehouse safety checklist

Before every shift: check that the emergency exits are clear, wear a high-visibility vest and safety boots, and inspect your forklift.
Forklifts are limited to 10 km/h inside the building. Stacked pallets may not exceed 4 levels.
The assembly point for fire evacuation is the north car park. Report any injury to the shift supervisor within 15 minutes.
"""),
    "expense": ("Expense and travel policy", "txt", """Expense and travel policy

The daily meal allowance for domestic travel is PKR 3,500. Hotels are capped at PKR 18,000 per night.
A manager can approve claims up to PKR 40,000. Anything above PKR 40,000 needs the approval of the Chief Executive Officer.
Claims must be submitted within 30 days of the expense, with receipts. Flights are economy class unless the CEO approves otherwise.
"""),
    "budget": ("Q3 budget and forecast", "txt", """Q3 budget and forecast (Finance only)

Total operating budget for the quarter is PKR 48.5 million. Salaries are PKR 21.0 million and fleet fuel is PKR 14.8 million.
Marketing is PKR 6.2 million. The contingency reserve is 2 percent of the total, which is PKR 0.97 million.
Forecast: revenue is expected to grow 7 percent over Q2, driven by the Karachi to Lahore corridor.
"""),
    "salary": ("Salary bands 2026", "txt", """Salary bands 2026 (People only)

Engineer I: PKR 180,000 to 260,000 per month. Engineer II: PKR 260,000 to 380,000. Senior engineer: PKR 380,000 to 520,000.
Sales executive: PKR 150,000 to 240,000 plus commission. Operations coordinator: PKR 120,000 to 190,000.
Annual review is in April. Increases above 12 percent need the approval of the Chief Executive Officer.
"""),
    "hiring": ("Hiring plan Q1", "md", """# Hiring plan, first quarter

We plan six hires: three engineers, two operations coordinators and one sales executive.
Engineering interviews take place on Tuesdays and Thursdays. Offers must be approved by the CEO.
The target is to fill every role within 45 days of opening it.
"""),
    "runbook": ("Incident response runbook", "md", """# Incident response runbook (Engineering)

A severity 1 incident is a customer-facing outage that lasts more than 10 minutes. Page the on-call engineer within 5 minutes.
Open a war room channel at once and name one incident lead. Escalate to the Chief Technology Officer if it is not resolved within 30 minutes.
A post-mortem must be written within 5 business days of every severity 1 incident.
"""),
    "pricing": ("Customer pricing sheet", "txt", """Customer pricing sheet (Sales)

The standard freight rate is PKR 62 per kilometre for a 10 tonne truck. Sales executives may offer a discount of up to 8 percent without approval.
A discount above 8 percent needs the approval of the Chief Executive Officer. Contracts longer than 12 months receive a 3 percent loyalty rebate.
Fuel surcharges are reviewed on the first day of each month.
"""),
}


def make_file(title, ext, body):
    """Bytes and content type for one demo document."""
    if ext == "docx":
        from docx import Document

        document = Document()
        for line in body.strip().split("\n"):
            document.add_paragraph(line)
        buffer = io.BytesIO()
        document.save(buffer)
        return buffer.getvalue(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    return body.encode(), "text/markdown" if ext == "md" else "text/plain"


def passphrase():
    return "-".join(secrets.choice(WORDS).capitalize() for _ in range(3)) + f"-{secrets.randbelow(90) + 10}"


class Command(BaseCommand):
    help = "Create the Northwind Logistics demo company with seven people and a week of simulated work, then check the Owner's controls."

    def add_arguments(self, parser):
        parser.add_argument("--remove", action="store_true", help="Delete the demo company and stop.")

    def handle(self, *args, **options):
        removed = 0
        for workspace in Workspace.objects.filter(name=COMPANY, is_protected=False):
            purge_workspace(workspace)
            removed += 1
        if removed:
            self.stdout.write(f"Removed the earlier {COMPANY} workspace.")
        if options["remove"]:
            return
        cache.clear()
        with override_settings(
            EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
            ALLOWED_HOSTS=list(settings.ALLOWED_HOSTS) + ["testserver"],
            ORIGIN_SECRET="",  # in-process calls skip the website proxy, so the origin secret does not apply
        ):
            self.build()

    # ------------------------------------------------------------------ helpers
    def call(self, client, method, path, data=None, **extra):
        kwargs = {**H, **extra}
        if data is not None and method != "get":
            kwargs["content_type"] = "application/json"
            data = json.dumps(data)
        response = getattr(client, method)(API + path, data, **kwargs) if data is not None else getattr(client, method)(API + path, **kwargs)
        try:
            payload = response.json()
        except ValueError:
            payload = {}
        return response.status_code, payload

    def upload(self, client, key, fields):
        title, ext, body = DOCS[key]
        content, mime = make_file(title, ext, body)
        response = client.post(API + "documents/", {"file": SimpleUploadedFile(f"{title.lower().replace(' ', '-')}.{ext}", content, content_type=mime), "title": title, **fields}, **H)
        return response.status_code, response.json()

    def ok(self, name, ok, note=""):
        self.results.append((name, bool(ok), note))
        self.stdout.write(f"  {'ok  ' if ok else 'FAIL'} {name}{' - ' + note if note and not ok else ''}")

    def step(self, title):
        self.stdout.write(f"\n{title}")

    # ------------------------------------------------------------------ the story
    def build(self):
        self.results = []
        passwords = {key: passphrase() for key in PEOPLE}
        clients = {key: Client(REMOTE_ADDR=p[3], HTTP_USER_AGENT=p[4]) for key, p in PEOPLE.items()}
        email = {key: f"{PEOPLE[key][0].split()[0].lower()}@{DOMAIN}" for key in PEOPLE}
        ids = {}

        self.step("1. The Chief Executive Officer opens the company")
        owner = clients["amina"]
        status, _ = self.call(owner, "post", "auth/signup/", {
            "username": email["amina"].split("@")[0], "company_slug": "northwind", "password": passwords["amina"], "display_name": PEOPLE["amina"][0], "account_type": "organization",
            "workspace_name": COMPANY, "designation": "Chief Executive Officer", "website": "northwind-logistics.example", "expected_size": 120,
        })
        self.ok("organization sign-up creates the workspace and its Owner", status == 201)
        self.workspace = Workspace.objects.get(name=COMPANY)

        departments = {}
        for name in ("Executive", "Operations", "Finance", "People", "Engineering", "Sales"):
            _, data = self.call(owner, "post", "departments/", {"name": name})
            departments[name] = data["department"]["id"]
        self.ok("six departments created", len(departments) == 6)

        self.step("2. People join: two by invitation, four created by the administrator")
        for key in ("bilal", "sara"):
            name, role, dept = PEOPLE[key][:3]
            _, data = self.call(owner, "post", "invites/", {"username": email[key].split("@")[0], "role": role, "department_id": departments[dept]})
            token = data["invite_url"].split("token=")[1]
            status, _ = self.call(clients[key], "post", "auth/accept-invite/", {"token": token, "display_name": name, "password": passwords[key]})
            self.ok(f"{name} accepts an invitation as {role}", status in (200, 201))
        admin = clients["bilal"]
        for key in ("omar", "hina", "zain", "imran"):
            name, role, dept = PEOPLE[key][:3]
            _, data = self.call(admin, "post", "members/", {"username": email[key].split("@")[0], "role": role, "department_id": departments[dept], "display_name": name})
            temp = data["temp_password"]
            self.call(clients[key], "post", "auth/login/", {"username": email[key], "password": temp})
            blocked = self.call(clients[key], "get", "documents/")[0]
            status, _ = self.call(clients[key], "post", "auth/change-password/", {"current": temp, "password": passwords[key]})
            self.ok(f"{name} is held at a forced password change, then works", blocked == 403 and status == 200)
        members = {m["email"]: m["id"] for m in self.call(owner, "get", "members/")[1]["members"]}
        ids = {key: members[email[key]] for key in PEOPLE}
        self.call(owner, "patch", f"members/{ids['sara']}/", {"managed_department_ids": [departments["People"]]})
        self.call(owner, "patch", f"members/{ids['omar']}/", {"managed_department_ids": [departments["Finance"]]})
        Membership.objects.filter(pk=ids["amina"]).update(department_id=departments["Executive"])  # setup only: the Owner sits in Executive
        self.ok("seven people in the workspace, one Owner", Membership.objects.filter(workspace=self.workspace).count() == 7 and Membership.objects.filter(workspace=self.workspace, role__code="owner").count() == 1)

        self.step("3. Everyone signs in; one person is turned away at the door")
        for key in PEOPLE:
            if key in ("amina", "bilal", "sara"):
                continue
            # accepting an invite or changing a password already signed them in; a fresh sign-in shows a normal working day
        for key in PEOPLE:
            clients[key] = Client(REMOTE_ADDR=PEOPLE[key][3], HTTP_USER_AGENT=PEOPLE[key][4])
            status, _ = self.call(clients[key], "post", "auth/login/", {"username": email[key], "password": passwords[key]})
            self.ok(f"{PEOPLE[key][0]} signs in", status == 200)
        stranger = Client(REMOTE_ADDR="198.51.100.200", HTTP_USER_AGENT=FIREFOX_LINUX)
        status, _ = self.call(stranger, "post", "auth/login/", {"username": email["zain"], "password": "wrong-password-123"})
        self.ok("a wrong password from an unknown address is refused", status == 401)

        self.step("4. Each person uploads documents")
        everyone = {"department_id": ""}
        up = lambda who, key, **f: self.upload(clients[who], key, f)
        docs = {}
        for who, key, fields in (
            ("amina", "handbook", everyone), ("amina", "leave", everyone), ("bilal", "itsec", everyone), ("bilal", "safety", everyone),
            ("omar", "expense", {}), ("omar", "budget", {}), ("sara", "salary", {}), ("sara", "hiring", {}),
            ("hina", "runbook", {}), ("zain", "pricing", {}),
        ):
            status, data = up(who, key, **fields)
            docs[key] = data.get("document", {}).get("id")
            self.ok(f"{PEOPLE[who][0]} uploads \"{DOCS[key][0]}\"", status == 201, str(data)[:80])
        status, _ = self.upload(clients["imran"], "handbook", {})
        self.ok("the read-only contractor cannot upload", status == 403)

        self.step("5. Access is decided and changed")
        s, _ = self.call(owner, "patch", f"documents/{docs['expense']}/", {"department_id": None})
        self.ok("the CEO makes the expense policy company-wide", s == 200)
        s, _ = self.call(owner, "patch", f"documents/{docs['hiring']}/", {"access_mode": "scope", "grants": {"roles": [], "departments": [departments["People"], departments["Engineering"]], "personas": []}})
        self.ok("the CEO shares the hiring plan with People and Engineering only", s == 200)
        s, _ = self.call(clients["hina"], "patch", f"documents/{docs['runbook']}/", {"department_id": None})
        self.ok("a member cannot move a document between departments", s == 403)
        self.call(admin, "patch", f"members/{ids['imran']}/", {"display_name": "Imran Siddiqui (contractor)"})

        def titles(who):
            return {d["title"] for d in self.call(clients[who], "get", "documents/")[1].get("documents", [])}

        seen = {key: titles(key) for key in PEOPLE}
        self.ok("the CEO sees all ten documents", len(seen["amina"]) == 10)
        self.ok("Hina sees company-wide and Engineering documents, not Finance, People or Sales", {"Employee handbook", "Incident response runbook", "Hiring plan Q1"} <= seen["hina"] and not ({"Q3 budget and forecast", "Salary bands 2026", "Customer pricing sheet"} & seen["hina"]))
        self.ok("Zain sees Sales documents but not the budget or salaries", "Customer pricing sheet" in seen["zain"] and not ({"Q3 budget and forecast", "Salary bands 2026"} & seen["zain"]))
        self.ok("Omar sees Finance documents but not salaries", "Q3 budget and forecast" in seen["omar"] and "Salary bands 2026" not in seen["omar"])
        self.ok("Sara sees salary bands and the hiring plan", {"Salary bands 2026", "Hiring plan Q1"} <= seen["sara"])
        self.ok("the contractor sees only company-wide documents", seen["imran"] and seen["imran"] <= {"Employee handbook", "Annual leave policy", "IT security policy", "Warehouse safety checklist", "Expense and travel policy"})

        self.step("6. Everyone asks the AI about their documents")
        asks = [
            ("amina", "How many days of annual leave do employees get?", "20 days"),
            ("amina", "What is the total operating budget for the quarter?", "48.5"),
            ("bilal", "How long must a password be, and how often is it changed?", "14 characters"),
            ("bilal", "Which number do I call for a security incident?", "4444"),
            ("sara", "What salary band applies to a Senior engineer?", "380,000"),
            ("omar", "What is the daily meal allowance for domestic travel?", "3,500"),
            ("omar", "How much is marketing in the Q3 budget?", "6.2"),
            ("hina", "What is a severity 1 incident and who is paged?", "10 minutes"),
            ("hina", "What salary band applies to a Senior engineer?", None),  # not hers to see
            ("zain", "What discount can a sales executive give without approval?", "8 percent"),
            ("zain", "What is the total operating budget for the quarter?", None),  # not his to see
            ("imran", "What speed limit applies to forklifts in the building?", "10 km/h"),
            ("imran", "What do I need to wear in the warehouse before a shift?", "boots"),
        ]
        answers = {}
        for who, question, expect in asks:
            thread = self.call(clients[who], "post", "chats/", {})[1]["thread"]["id"]
            status, data = self.call(clients[who], "post", f"chats/{thread}/messages/", {"question": question})
            blob = json.dumps(data)
            answers[(who, question)] = (thread, data)
            if expect:
                self.ok(f"{PEOPLE[who][0]}: \"{question[:48]}\" is answered from a source", status == 200 and expect in blob, f"status {status}")
            else:
                leaked = "380,000" in blob or "48.5" in blob
                self.ok(f"{PEOPLE[who][0]}: \"{question[:48]}\" reveals nothing they may not see", status == 200 and not leaked, f"status {status}")
        # ratings
        thread, data = answers[("amina", asks[0][1])]
        message_id = next((m["id"] for m in data.get("messages", []) if m.get("kind") == "assistant"), None) or (data.get("message") or {}).get("id")
        if message_id:
            s, _ = self.call(clients["amina"], "post", f"chats/{thread}/messages/{message_id}/rating/", {"rating": 1})
            self.ok("an answer is marked helpful", s == 200)
        thread, data = answers[("zain", asks[10][1])]
        message_id = next((m["id"] for m in data.get("messages", []) if m.get("kind") == "assistant"), None) or (data.get("message") or {}).get("id")
        if message_id:
            s, _ = self.call(clients["zain"], "post", f"chats/{thread}/messages/{message_id}/rating/", {"rating": -1})
            self.ok("an answer is marked not helpful", s == 200)
        for who, query in (("hina", "incident"), ("omar", "travel"), ("sara", "hiring"), ("zain", "pricing"), ("bilal", "security")):
            self.call(clients[who], "get", f"documents/?q={query}")

        self.step("7. Team chat, rooms and the meeting assistant")
        general = next(r["id"] for r in self.call(owner, "get", "rooms/")[1]["rooms"] if r["is_general"])
        _, r = self.call(owner, "post", "rooms/", {"name": "Leadership", "scope": "members", "member_ids": [ids["bilal"], ids["sara"], ids["omar"]], "description": "Heads of department"})
        leadership = r["room"]["id"]
        _, r = self.call(clients["omar"], "post", "rooms/", {"name": "Finance desk", "scope": "department", "department_id": departments["Finance"]})
        finance_desk = r["room"]["id"]
        _, r = self.call(admin, "post", "rooms/", {"name": "Launch planning", "scope": "workspace", "meeting_assistant": True, "description": "Plan the Lahore depot launch"})
        planning = r["room"]["id"]
        say = lambda who, room, text: self.call(clients[who], "post", f"rooms/{room}/messages/", {"content": text})
        say("amina", general, "Welcome to Northwind on DocuTrust. Questions about any policy can go to the AI chat; every answer shows its source.")
        say("hina", general, "Thanks. Is the office open on 31 December?")
        say("sara", general, "The handbook says we close from 25 December to 1 January.")
        say("zain", general, "Heading to the Lahore client meeting now.")
        say("amina", leadership, "Please review the Q3 numbers before Thursday.")
        say("omar", leadership, "Fuel is tracking 3 percent over plan, details in the budget file.")
        say("omar", finance_desk, "Invoice 20260451 from the fuel supplier is approved for payment.")
        status, _ = say("zain", finance_desk, "Can I see the invoices?")
        self.ok("Zain cannot read or write the Finance desk room", status in (403, 404))
        status, _ = say("imran", general, "Hello from the warehouse")
        self.ok("the read-only contractor cannot post in a room", status == 403)
        status, _ = say("zain", leadership, "hi")
        self.ok("Zain cannot enter the Leadership room", status in (403, 404))
        mail.outbox.clear()
        say("sara", planning, "Can we hold the Lahore launch review on Thursday at 3pm?")
        say("bilal", planning, "works for me")
        say("amina", planning, "ok great")
        booked = Meeting.objects.filter(room_id=planning).exclude(cancelled_at__isnull=False).count()
        self.ok("the meeting assistant books the agreed meeting once", booked == 1, f"{booked} meetings")
        status, data = say("zain", general, "Customer paid with card 4111 1111 1111 1111, please note it down")
        self.ok("a message with a card number is blocked by moderation", status in (400, 403, 422), f"status {status}")

        self.step("8. Everyone else's day: announcements, notes, forms, attendance, versions")
        self.call(owner, "post", "announcements/", {"title": "Head office closed 25 December to 1 January", "body": "Warehouses run normal shifts. Contact your supervisor for cover.", "level": "important", "pinned": True})
        self.call(clients["hina"], "post", "notes/", {"title": "Runbook follow-ups", "body": "Add the database failover steps."})
        status, data = self.call(clients["hina"], "post", "forms/generate/", {"template": "leave_application", "values": {"leave_type": "Annual", "from_date": "14 December 2026", "to_date": "18 December 2026", "reason": "I am attending a family wedding."}})
        self.ok("Hina drafts a leave application", status == 200, f"status {status} {str(data)[:80]}")
        for key in PEOPLE:
            self.call(clients[key], "post", "attendance/check-in/", {"note": "On site" if key not in ("hina", "zain") else "Remote"})
        for key in ("amina", "bilal", "sara", "omar", "imran"):
            self.call(clients[key], "post", "attendance/check-out/", {})
        v2 = clients["omar"].post(API + f"documents/{docs['budget']}/versions/", {"file": SimpleUploadedFile("q3-budget-v2.txt", (DOCS["budget"][2] + "\nRevision: fuel reforecast raised to PKR 15.1 million.\n").encode(), content_type="text/plain"), "note": "Fuel reforecast"}, **H)
        self.ok("Omar uploads a revised version of the budget", v2.status_code == 201)
        self.call(owner, "get", "usage/")
        self.call(owner, "get", "ai-settings/")

        self.step("9. What the Owner sees")
        s, summary = self.call(owner, "get", "audit/summary/")
        people = {p["id"]: p for p in summary.get("people", [])}
        self.ok("the audit overview lists all seven people", len(people) == 7)
        self.ok("every person has recorded activity", all(p["events"] > 0 for p in people.values()), str({p["display_name"]: p["events"] for p in people.values() if p["events"] == 0}))
        s, feed = self.call(owner, "get", "audit/?limit=200")
        events = feed.get("events", [])
        self.ok("the log shows who, what and when", s == 200 and events and all(e["actor"] and e["event_type"] and e["timestamp"] for e in events))
        self.ok("every event records where it came from", all(e["details"].get("ip") and e["details"].get("device") for e in events))
        zain_events = self.call(owner, "get", f"audit/users/{ids['zain']}/")[1].get("events", [])
        zain_types = {e["event_type"] for e in zain_events}
        self.ok("Zain's own timeline shows his sign-ins, searches, questions and the blocked message", {"auth.login", "chat.question", "document.search", "moderation.flag"} <= zain_types, str(sorted(zain_types)))
        self.ok("Zain's timeline shows his phone and address", any(e["details"].get("ip") == PEOPLE["zain"][3] and e["details"].get("device") == "Safari on iOS" for e in zain_events))
        self.ok("the failed sign-in from the unknown address is on record", any(e["event_type"] == "auth.login.fail" for e in self.call(owner, "get", "audit/?type=auth.login.fail")[1].get("events", [])) or AuditEvent.objects.filter(workspace=self.workspace, event_type="auth.login.fail").exists())
        self.ok("a member cannot open the audit log", self.call(clients["hina"], "get", "audit/")[0] == 403)
        self.ok("a manager cannot open the audit log", self.call(clients["omar"], "get", "audit/")[0] == 403)
        self.ok("the Owner can download the log as CSV", owner.get(API + "audit/export/", **H).status_code == 200)
        valid, count, bad, _ = verify_chain(self.workspace.id)
        self.ok("the hash chain verifies", valid and bad is None, f"{count} events")
        s, mine = self.call(clients["hina"], "get", "activity/")
        self.ok("each person can read their own activity, and only their own", s == 200 and all(e["actor_id"] == ids["hina"] for e in mine.get("events", [])))

        self.step("10. The Owner pauses and restores access")
        s, _ = self.call(clients["sara"], "post", f"members/{ids['hina']}/deactivate/")
        self.ok("a manager cannot pause someone outside their department", s == 403)
        s, _ = self.call(admin, "post", f"members/{ids['amina']}/deactivate/")
        self.ok("an administrator cannot pause the Owner", s == 403)
        s, _ = self.call(owner, "post", f"members/{ids['amina']}/deactivate/")
        self.ok("the Owner cannot pause themselves", s == 403)
        still_in = self.call(clients["zain"], "get", "documents/")[0]
        s, _ = self.call(owner, "post", f"members/{ids['zain']}/deactivate/", {"reason": "Card number pasted into General chat; paused while we review"})
        self.ok("the Owner pauses Zain while he is signed in", still_in == 200 and s == 200)
        self.ok("his open session stops working at once", self.call(clients["zain"], "get", "documents/")[0] == 401)
        s, _ = self.call(Client(REMOTE_ADDR=PEOPLE["zain"][3], HTTP_USER_AGENT=PEOPLE["zain"][4]), "post", "auth/login/", {"username": email["zain"], "password": passwords["zain"]})
        self.ok("he cannot sign in again", s == 401)
        s, _ = self.call(owner, "post", f"members/{ids['zain']}/reactivate/")
        back = Client(REMOTE_ADDR=PEOPLE["zain"][3], HTTP_USER_AGENT=PEOPLE["zain"][4])
        s2, _ = self.call(back, "post", "auth/login/", {"username": email["zain"], "password": passwords["zain"]})
        self.ok("restoring access lets him sign in again", s == 200 and s2 == 200)
        s, _ = self.call(owner, "post", f"members/{ids['imran']}/deactivate/", {"reason": "Contract ended on 30 November"})
        self.ok("the Owner pauses the contractor, and leaves that pause in place", s == 200)
        paused = self.call(owner, "get", "audit/?type=member.deactivate")[1].get("events", [])
        self.ok("the reason for a pause is on record", any(e["details"].get("reason", "").startswith("Card number") for e in paused))
        types = {e["event_type"] for e in self.call(owner, "get", "audit/?type=member.")[1].get("events", [])}
        self.ok("pausing and restoring are themselves in the log", {"member.deactivate", "member.reactivate"} <= types)
        valid, count, bad, head = verify_chain(self.workspace.id)
        self.ok("the chain still verifies at the end", valid and bad is None, f"{count} events")

        self.write_logins(email, passwords, departments)
        failed = [name for name, ok, _ in self.results if not ok]
        self.stdout.write(f"\n{len(self.results) - len(failed)}/{len(self.results)} checks passed. {AuditEvent.objects.filter(workspace=self.workspace).count()} events recorded.")
        if failed:
            self.stdout.write("Failed: " + "; ".join(failed))
            raise SystemExit(1)

    def write_logins(self, email, passwords, departments):
        path = Path(settings.BASE_DIR) / "data" / "demo_northwind_logins.md"
        path.parent.mkdir(exist_ok=True)
        lines = [
            f"# {COMPANY}: demo sign-ins\n",
            "Local demo data only. Sign in at http://127.0.0.1:3100/login. Delete it all with `python manage.py seed_demo_company --remove`.\n",
            "| Person | Role | Department | Email | Password |",
            "| --- | --- | --- | --- | --- |",
        ]
        for key, (name, role, dept, *_rest) in PEOPLE.items():
            lines.append(f"| {name} | {role.title()} | {dept or 'Executive'} | {email[key]} | {passwords[key]} |")
        lines += ["", "What each person can do:", ""]
        for key, p in PEOPLE.items():
            lines.append(f"- **{p[0]}**: {p[5]}")
        lines += ["", "The audit log shows simulated addresses and browsers (documentation ranges), so the \"From\" column reads like a real company.", ""]
        path.write_text("\n".join(lines), encoding="utf-8")
        path.chmod(0o600)
        self.stdout.write(f"\nSign-in details written to {path}")
