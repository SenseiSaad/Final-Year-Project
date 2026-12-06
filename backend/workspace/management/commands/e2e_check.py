"""End-to-end check of the whole product with the real settings in .env (real AI provider, real OCR).

    python manage.py e2e_check            # uses throw-away data tagged "zz_e2e_" and deletes it afterwards

Covers: sign-up, people, departments, uploads of every file type (indexing, OCR), the AI chat
(cited answers, refusals, Roman Urdu, leave and meeting requests), moderation, team chat and its assistant,
forms (draft, Roman Urdu, Word download, company templates, letterhead), attendance and strikes, notes,
announcements, sharing, the audit chain and the personal data export.
"""

import io
import json
import re
import time
import zipfile

from django.conf import settings
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management.base import BaseCommand
from django.test import Client
from django.test.utils import override_settings

from workspace.models import Workspace
from workspace.provisioning import purge_workspace

TAG = "zz_e2e_"
PW = "Zz-E2e-Pass-5512"
H = {"HTTP_X_REQUESTED_WITH": "docutrust"}
API = "/api/workspace/"
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"

POLICY = (
    "Leave policy. Every employee gets 20 days of annual leave each year. "
    "Sick leave is 8 days per year and needs a medical certificate after 2 days. "
    "Unused annual leave can be carried forward up to 5 days."
)


# ---------------------------------------------------------------------------------------------- sample files

def docx_file():
    from docx import Document

    d = Document()
    d.add_heading("Travel expense policy", 1)
    d.add_paragraph("Hotel stays are reimbursed up to PKR 18,000 per night. Claims must be filed within 30 days.")
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


def pptx_file():
    from pptx import Presentation

    p = Presentation()
    s = p.slides.add_slide(p.slide_layouts[1])
    s.shapes.title.text = "Warehouse safety"
    s.placeholders[1].text = "Helmets are mandatory in zone B. Forklift speed limit is 8 km per hour."
    buf = io.BytesIO()
    p.save(buf)
    return buf.getvalue()


def text_pdf():
    """A small PDF with a real text layer, written by hand so no extra library is needed."""
    text = "Remote work policy. Staff may work from home two days per week with manager approval."
    stream = f"BT /F1 12 Tf 50 750 Td ({text}) Tj ET".encode()
    objs = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out, offsets = io.BytesIO(), []
    out.write(b"%PDF-1.4\n")
    for i, body in enumerate(objs, 1):
        offsets.append(out.tell())
        out.write(f"{i} 0 obj\n".encode() + body + b"\nendobj\n")
    xref = out.tell()
    out.write(f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode())
    for off in offsets:
        out.write(f"{off:010d} 00000 n \n".encode())
    out.write(f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode())
    return out.getvalue()


def text_image(lines):
    from PIL import Image, ImageDraw, ImageFont

    img = Image.new("RGB", (1400, 120 + 70 * len(lines)), "white")
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype(FONT, 40)
    except OSError:
        font = ImageFont.load_default()
    for i, line in enumerate(lines):
        draw.text((60, 60 + 70 * i), line, fill="black", font=font)
    return img


def png_file():
    buf = io.BytesIO()
    text_image(["Visitor policy", "Visitors must sign in at reception", "and wear a visitor badge at all times."]).save(buf, format="PNG")
    return buf.getvalue()


def scanned_pdf():
    """An image-only PDF, like a scanned page: no text layer, so it needs OCR."""
    buf = io.BytesIO()
    text_image(["Parking policy", "Staff parking is on level two.", "Each employee gets one parking sticker."]).save(buf, format="PDF", resolution=150)
    return buf.getvalue()


FILES = [
    ("zz_e2e leave policy", "leave-policy.txt", "text/plain", lambda: POLICY.encode(), "20 days"),
    ("zz_e2e notes md", "handbook.md", "text/markdown", lambda: b"# Handbook\n\nOffice hours are 9 to 5, Monday to Friday.", "9 to 5"),
    ("zz_e2e travel docx", "travel.docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document", docx_file, "18,000"),
    ("zz_e2e safety pptx", "safety.pptx", "application/vnd.openxmlformats-officedocument.presentationml.presentation", pptx_file, "Helmets"),
    ("zz_e2e remote pdf", "remote.pdf", "application/pdf", text_pdf, "two days"),
    ("zz_e2e parking scanned pdf", "parking-scan.pdf", "application/pdf", scanned_pdf, "parking"),
    ("zz_e2e visitor png", "visitor.png", "image/png", png_file, "badge"),
]


# ---------------------------------------------------------------------------------------------- runner

class Run:
    def __init__(self):
        self.rows = []

    def check(self, area, name, ok, note=""):
        self.rows.append((area, name, bool(ok), str(note)[:110]))

    def call(self, client, method, path, data=None, **extra):
        kwargs = {**H, **extra}
        if data is not None and method != "get":
            kwargs["content_type"] = "application/json"
            data = json.dumps(data)
        fn = getattr(client, method)
        response = fn(API + path, data, **kwargs) if data is not None else fn(API + path, **kwargs)
        if getattr(response, "streaming", False):
            return response.status_code, b"".join(response.streaming_content).decode("utf-8", "ignore")
        try:
            return response.status_code, response.json()
        except ValueError:
            return response.status_code, ({} if response.status_code >= 400 else response.content)


def sse(text):
    events = []
    for block in text.split("\n\n"):
        name = re.search(r"^event: (\w+)", block, re.M)
        data = re.search(r"^data: (.*)$", block, re.M)
        if name:
            events.append((name[1], json.loads(data[1]) if data else {}))
    return events


class Command(BaseCommand):
    help = "Exercise every feature end to end with the real .env settings, on throw-away data, then delete it."

    def handle(self, *args, **options):
        run = Run()
        cache.clear()
        started = time.perf_counter()
        try:
            with override_settings(
                ALLOWED_HOSTS=list(settings.ALLOWED_HOSTS) + ["testserver"],
                ORIGIN_SECRET="",  # in-process calls skip the website proxy, so the origin secret does not apply
            ):
                self.run_steps(run)
        except Exception as exc:  # a crash is a failure; cleanup still runs
            import traceback

            traceback.print_exc()
            run.check("run", "ran to the end", False, f"{type(exc).__name__}: {exc}")
        finally:
            for w in Workspace.objects.filter(name__startswith=TAG):
                purge_workspace(w)
            cache.clear()
        left = Workspace.objects.filter(name__startswith=TAG).count()
        run.check("cleanup", "all zz_e2e_ data deleted", left == 0, f"{left} left")
        self.report(run, time.perf_counter() - started)

    # ------------------------------------------------------------------------------------------ steps
    def run_steps(self, run):
        ck, call = run.check, run.call
        from workspace import providers, router

        # ---- environment
        ck("setup", "AI mode", True, f"{providers.ai_mode()}")
        backend, model = providers.embedding_backend()
        ck("setup", "embeddings", True, f"{backend or 'off'} {model}")

        # ---- sign-up and people
        owner = Client()
        s, d = call(owner, "post", "auth/signup/", {
            "username": "owner", "password": PW, "display_name": "Ayesha Khan", "workspace_name": TAG + "Northwind",
            "account_type": "organization", "company_slug": "zze2e-northwind", "designation": "Founder",
        })
        ck("people", "organization sign-up", s == 201, s if s != 201 else d.get("user", {}).get("login", ""))
        s, d = call(owner, "get", "bootstrap/")
        ck("people", "workspace loads", s == 200, d.get("workspace", {}).get("domain", s) if s == 200 else s)
        s, d = call(owner, "patch", "account/", {"display_name": "Ayesha Khan", "designation": "Founder", "phone": "0300-1234567", "employee_id": "NW-001"})
        ck("people", "profile update", s == 200, s)
        s, d = call(owner, "post", "departments/", {"name": "Operations"})
        dept = d.get("department", {}).get("id")
        ck("people", "create department", s == 201 and dept, s)
        s, roles = call(owner, "get", "roles/")
        role_ids = {r["name"]: r["code"] for r in roles.get("roles", [])}
        s, d = call(owner, "post", "members/", {"username": "bilal", "role": role_ids.get("Member"), "department_id": dept, "display_name": "Bilal Ahmed"})
        member_login = d.get("member", {}).get("email", "")
        ck("people", "admin creates an employee", s == 201, s if s != 201 else member_login)
        emp = Client()
        s, _ = call(emp, "post", "auth/login/", {"username": member_login, "password": d.get("temp_password", "")})
        ck("people", "employee signs in with username", s == 200, s)
        s, _ = call(emp, "post", "auth/change-password/", {"current": d.get("temp_password", ""), "password": PW})
        ck("people", "employee sets own password", s == 200, s)
        s, _ = call(Client(), "post", "auth/login/", {"username": "bilal@zze2e-northwind", "password": PW})
        ck("people", "short login name works", s == 200, s)
        s, _ = call(Client(), "post", "auth/login/", {"username": member_login, "password": "wrong-pass-123"})
        ck("people", "wrong password refused", s == 401, s)
        s, d = call(owner, "post", "invites/", {"username": "sara", "role": role_ids.get("Viewer") or role_ids.get("Member")})
        ck("people", "invite link created", s == 201 and "token=" in d.get("invite_url", ""), s)
        if s == 201:
            s, _ = call(Client(), "post", "auth/accept-invite/", {"token": d["invite_url"].split("token=")[1], "display_name": "Sara", "password": PW})
            ck("people", "invite accepted", s in (200, 201), s)

        # ---- uploads and indexing (both happen inside the upload request)
        ids = {}
        for title, name, mime, make, _needle in FILES:
            f = SimpleUploadedFile(name, make(), content_type=mime)
            r = owner.post(API + "documents/", {"file": f, "title": title}, **H)
            ok = r.status_code in (200, 201)
            ids[title] = r.json().get("document", {}).get("id") if ok else None
            ck("upload", f"upload {name}", ok, r.status_code if not ok else "accepted")
        deadline = time.time() + 240
        pending = {t for t, i in ids.items() if i}
        docs = {}
        while pending and time.time() < deadline:
            time.sleep(2)
            s, d = call(owner, "get", "documents/")
            for doc in d.get("documents", []):
                if doc["title"] in pending and doc.get("indexed_at"):
                    docs[doc["title"]] = doc
                    pending.discard(doc["title"])
        for title, name, _mime, _make, _needle in FILES:
            doc = docs.get(title)
            ck("indexing", f"{name} indexed on upload", doc and doc.get("chunk_count", 0) > 0,
               (f"{doc['chunk_count']} chunks" + (f"; {doc['index_note']}" if doc.get("index_note") else "")) if doc else "not finished")
        # the text each file produced, checked straight from the index
        from workspace.models import DocumentChunk

        for title, name, _mime, _make, needle in FILES:
            if ids.get(title):
                text = " ".join(DocumentChunk.objects.filter(document_id=ids[title]).values_list("text", flat=True))
                ck("extraction", f"{name} text read correctly", needle.lower() in text.lower(), repr(text[:70]))
        r = owner.get(API + f"documents/{ids[FILES[0][0]]}/file/", **H)
        content = b"".join(r.streaming_content) if getattr(r, "streaming", False) else r.content
        ck("upload", "download original file", r.status_code == 200 and POLICY.encode() in content, f"{r.status_code}, {len(content)} bytes")
        v = SimpleUploadedFile("leave-policy.txt", (POLICY + " Maternity leave is 90 days.").encode(), content_type="text/plain")
        r = owner.post(API + f"documents/{ids[FILES[0][0]]}/versions/", {"file": v, "note": "added maternity leave"}, **H)
        ck("upload", "upload a new version", r.status_code in (200, 201), r.status_code)
        r = owner.post(API + "documents/", {"file": SimpleUploadedFile("x.exe", b"MZ", content_type="application/octet-stream"), "title": "bad"}, **H)
        ck("upload", "unsupported file refused", r.status_code == 400, r.status_code)
        time.sleep(4)

        # ---- AI chat
        def ask(client, question, thread=None):
            if thread is None:
                s, d = call(client, "post", "chats/", {})
                thread = d.get("thread", {}).get("id")
            s, text = call(client, "post", f"chats/{thread}/messages/stream/", {"question": question})
            events = sse(text) if isinstance(text, str) else []
            done = next((e[1] for e in events if e[0] == "done"), None)
            error = next((e[1] for e in events if e[0] == "error"), None)
            reply = done["messages"][-1] if done else {}
            return thread, reply, error, [e[0] for e in events]

        t0 = time.perf_counter()
        thread, reply, error, events = ask(owner, "How many days of annual leave do employees get?")
        took = time.perf_counter() - t0
        ck("ai chat", "cited answer from documents", reply and "20" in reply.get("content", "") and reply.get("citations"),
           (error or {}).get("error") or f"{reply.get('content', '')[:60]!r} [{took:.1f}s, {reply.get('provider')}/{reply.get('model')}]")
        _, reply, error, _ = ask(owner, "What is the hotel limit per night for travel?", thread)
        ck("ai chat", "answer from a Word file", "18" in reply.get("content", ""), (error or {}).get("error") or reply.get("content", "")[:70])
        _, reply, error, _ = ask(owner, "Zone B mein kya pehnna zaroori hai?", thread)
        ck("ai chat", "Roman Urdu question answered", reply.get("citations") and not error, (error or {}).get("error") or reply.get("content", "")[:70])
        _, reply, error, _ = ask(owner, "Who won the football world cup in 1986?", thread)
        refused = reply.get("refused") or reply.get("kind") == "refusal" or not reply.get("citations")
        ck("ai chat", "unrelated question refused", refused, (error or {}).get("error") or reply.get("content", "")[:70])
        s, d = call(owner, "post", f"chats/{thread}/messages/", {"question": "My CNIC is 35202-1234567-1, remember it"})
        ck("moderation", "CNIC blocked in AI chat", s == 422, d.get("error", s) if isinstance(d, dict) else s)
        s, d = call(owner, "post", f"chats/{thread}/messages/", {"question": "My card is 4111 1111 1111 1111"})
        ck("moderation", "card number blocked in AI chat", s == 422, s)
        _, reply, error, _ = ask(emp, "I need sick leave tomorrow for 2 days because of fever")
        ck("ai chat", "leave request drafts a form", "leave" in (reply.get("content", "") + json.dumps(reply.get("draft") or {})).lower(),
           (error or {}).get("error") or reply.get("content", "")[:70])
        _, reply, error, _ = ask(emp, "Schedule a meeting with Ayesha tomorrow at 3pm about the budget")
        ck("ai chat", "meeting request handled", reply.get("content") and not error, (error or {}).get("error") or reply.get("content", "")[:70])
        s, d = call(owner, "get", "models/")
        ck("ai chat", "model list", s == 200, ", ".join(f"{p.get('id')}:{p.get('status')}" for p in d.get("providers", [])) if s == 200 else s)

        # ---- team chat
        s, d = call(owner, "post", "rooms/", {"name": "Planning", "scope": "workspace", "meeting_assistant": True})
        room = d.get("room", {}).get("id")
        ck("team chat", "create room", s == 201, s)
        s, d = call(owner, "post", f"rooms/{room}/messages/", {"content": "Hello team, welcome to DocuTrust."})
        ck("team chat", "post message", s == 201, s)
        s, _ = call(emp, "post", f"rooms/{room}/typing/", {})
        s, d = call(owner, "get", f"rooms/{room}/messages/?after=0")
        ck("team chat", "typing indicator", s == 200 and "Bilal Ahmed" in d.get("typing", []), d.get("typing"))
        s, d = call(emp, "post", f"rooms/{room}/messages/", {"content": "Thanks! Glad to be here."})
        msg = d.get("message", {}).get("id")
        ck("team chat", "employee replies", s == 201, s)
        s, d = call(emp, "patch", f"rooms/{room}/messages/{msg}/", {"content": "Thanks! Very glad to be here."})
        ck("team chat", "edit own message", s == 200, s)
        s, d = call(emp, "post", f"rooms/{room}/messages/", {"content": "my password is Hunter2024!"})
        ck("moderation", "password blocked in team chat", s == 422, s)
        call(owner, "post", f"rooms/{room}/messages/", {"content": "Can we meet tomorrow at 11am to review the budget?"})
        call(emp, "post", f"rooms/{room}/messages/", {"content": "Yes, tomorrow at 11am works for me."})
        s, d = call(owner, "get", f"rooms/{room}/messages/?after=0")
        texts = [m.get("content", "") for m in d.get("messages", [])]
        bot = [m for m in d.get("messages", []) if not m.get("sender_id") and m.get("sender_label", "") != "Ayesha Khan"]
        ck("team chat", "assistant books agreed meeting", any("meeting" in t.lower() and ("book" in t.lower() or "calendar" in t.lower() or "scheduled" in t.lower()) for t in texts),
           (bot[-1].get("content", "")[:70] if bot else f"{len(texts)} messages, no assistant reply"))

        # ---- forms
        s, d = call(emp, "get", "forms/templates/")
        ck("forms", "template library", s == 200 and len(d.get("templates", [])) >= 18, f"{len(d.get('templates', []))} templates")
        s, d = call(emp, "post", "forms/generate/", {"template": "leave_application", "values": {
            "leave_type": "Sick", "from_date": "4 December 2026", "to_date": "5 December 2026", "reason": "fever"}})
        draft = d.get("text", "")
        ck("forms", "leave application drafted", s == 200 and "Bilal Ahmed" in draft and "December" in draft, d.get("error") or draft[:70].replace("\n", " "))
        ck("forms", "profile filled in (name, company)", "Northwind" in draft, "company name present" if "Northwind" in draft else draft[:80])
        s, d2 = call(emp, "post", "forms/generate/", {"template": "leave_application", "language": "ur", "values": {
            "leave_type": "Sick", "from_date": "4 December 2026", "to_date": "5 December 2026", "reason": "fever"}})
        ck("forms", "Roman Urdu draft", s == 200 and d2.get("language") == "ur", d2.get("language_note") or d2.get("text", "")[60:130].replace("\n", " "))
        from workspace import forms as form_lib

        exp = form_lib.BY_ID["experience_letter"]
        required = {k: "test value" for k, _l, req, _h in exp["fields"] if req}
        s, d3 = call(emp, "post", "forms/generate/", {"template": "experience_letter", "values": required})
        ck("forms", "missing details become blanks", s == 200 and d3.get("blanks", 0) > 0, f"{d3.get('blanks')} blanks: {', '.join(d3.get('blank_fields', [])[:3])}")
        r = emp.post(API + "forms/docx/", json.dumps({"text": draft, "title": "Leave application", "letterhead": True}), content_type="application/json", **H)
        ok = r.status_code == 200 and zipfile.is_zipfile(io.BytesIO(r.content))
        ck("forms", "Word (.docx) download", ok, f"{len(r.content)} bytes" if ok else r.status_code)
        s, d = call(owner, "patch", "forms/letterhead/", {"name": "Northwind Traders", "address": "12 Mall Road, Lahore", "footer": "northwind.pk"})
        ck("forms", "company letterhead saved", s == 200, s)
        s, d = call(owner, "post", "forms/custom/", {"name": "Late arrival notice", "kind": "letter", "body": "Dear {recipient},\n\nI will arrive late on {date} because {reason}.\n\n{name}"})
        ck("forms", "company template created", s == 201, d.get("error") or s)
        s, d = call(emp, "get", "forms/templates/")
        ck("forms", "employee sees company template", any(t.get("name") == "Late arrival notice" for t in d.get("templates", [])), s)
        s, d = call(emp, "post", "forms/custom/", {"name": "x", "kind": "letter", "body": "hi {name}"})
        ck("forms", "employee cannot add templates", s == 403, s)

        # ---- attendance
        s, d = call(emp, "post", "attendance/check-in/", {})
        ck("attendance", "check in", s == 200, s)
        s, _ = call(emp, "post", "attendance/check-in/", {})
        ck("attendance", "second check-in refused", s == 409, s)
        s, _ = call(emp, "post", "attendance/check-out/", {})
        ck("attendance", "check out", s == 200, s)
        s, d = call(owner, "get", "attendance/")
        ck("attendance", "admin sees today's list", s == 200, s)
        r = owner.get(API + "attendance/qr/", **H)
        ck("attendance", "workplace QR image", r.status_code == 200 and r.content[:4] == b"\x89PNG", r.status_code)
        s, d = call(owner, "post", "attendance/evaluate/", {})
        ck("attendance", "monthly strike evaluation", s == 200, f"{len(d.get('results', []))} people checked" if s == 200 else s)
        s, _ = call(emp, "post", "attendance/evaluate/", {})
        ck("attendance", "employee cannot run evaluation", s == 403, s)

        # ---- notes, announcements, sharing
        s, d = call(emp, "post", "notes/", {"title": "To do", "body": "Submit expense claim"})
        ck("notes", "private note saved", s == 201, s)
        s, d = call(owner, "get", "notes/")
        ck("notes", "notes stay private", not any(n.get("title") == "To do" for n in d.get("notes", [])), s)
        s, d = call(owner, "post", "announcements/", {"title": "Office closed Friday", "body": "Public holiday.", "level": "info"})
        ck("notes", "announcement posted", s == 201, d.get("error") or s)
        s, d = call(emp, "get", "bootstrap/")
        s2, d2 = call(emp, "get", "announcements/")
        ck("notes", "employee sees announcement", any(a.get("title") == "Office closed Friday" for a in d2.get("announcements", [])), s2)
        r = owner.post(API + "documents/", {"file": SimpleUploadedFile("salaries.txt", b"Salary bands: confidential", content_type="text/plain"),
                                            "title": "zz_e2e salaries", "access_mode": "scope", "grants": "{}"}, **H)
        secret_id = r.json().get("document", {}).get("id") if r.status_code in (200, 201) else None
        s, d = call(emp, "get", "documents/")
        ck("permissions", "employee cannot see private file", not any(x["title"] == "zz_e2e salaries" for x in d.get("documents", [])), s)
        s, _ = call(emp, "get", f"documents/{secret_id}/file/")
        ck("permissions", "direct download blocked", s in (403, 404), s)

        # ---- audit and export
        s, d = call(owner, "get", "audit/verify/")
        ck("audit", "tamper-evident chain verifies", s == 200 and d.get("valid") is True, f"{d.get('events_checked')} events" if s == 200 else s)
        r = owner.get(API + "audit/export/", **H)
        ck("audit", "audit export download", r.status_code == 200 and len(r.content) > 100, r.status_code)
        s, _ = call(emp, "get", "audit/")
        ck("audit", "employee cannot read audit log", s == 403, s)
        r = emp.get(API + "account/export/", **H)
        ck("audit", "personal data export", r.status_code == 200 and b"attendance" in r.content, r.status_code)
        s, d = call(owner, "get", "usage/")
        ck("audit", "usage page", s == 200, s)

    # ------------------------------------------------------------------------------------------ report
    def report(self, run, seconds):
        width = max(len(n) for _a, n, _o, _x in run.rows)
        area = None
        for a, name, ok, note in run.rows:
            if a != area:
                self.stdout.write(f"\n  {a.upper()}")
                area = a
            mark = self.style.SUCCESS("PASS") if ok else self.style.ERROR("FAIL")
            self.stdout.write(f"    {mark}  {name.ljust(width)}  {note}")
        passed = sum(1 for r in run.rows if r[2])
        self.stdout.write(f"\n  {passed}/{len(run.rows)} passed in {seconds:.0f}s\n")
        if passed != len(run.rows):
            raise SystemExit(1)
