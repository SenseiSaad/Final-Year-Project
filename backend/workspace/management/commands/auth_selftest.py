"""End-to-end check of sign-in, workspaces and role rules on throw-away data tagged "zz_test_"."""

import json
import os
import logging
import re
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core import mail
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management.base import BaseCommand
from django.test import Client
from django.test.utils import override_settings
from django.utils import timezone

from workspace import authn
from workspace.audit import verify_chain
from workspace.models import AuditEvent, Invite, Membership, Workspace, WorkspaceDocument
from workspace.provisioning import purge_workspace

TAG = "zz_test_"
PW = "Zz-Test-Pass-7391"
H = {"HTTP_X_REQUESTED_WITH": "docutrust"}
API = "/api/workspace/"


class Collect(logging.Handler):
    def __init__(self):
        super().__init__()
        self.lines = []

    def emit(self, record):
        self.lines.append(record.getMessage())


class Run:
    def __init__(self):
        self.rows, self.bodies, self.secrets = [], [], set()

    def check(self, name, ok, note=""):
        self.rows.append((name, bool(ok), note))

    def call(self, client, method, path, data=None, expect=None, **extra):
        kwargs = {**H, **extra}
        if data is not None and method != "get" and not extra.get("content_type") and "multipart" not in str(extra):
            kwargs["content_type"] = "application/json"
            data = json.dumps(data)
        response = getattr(client, method)(API + path, data, **kwargs) if data is not None else getattr(client, method)(API + path, **kwargs)
        self.bodies.append(response.content.decode("utf-8", "ignore"))
        try:
            payload = response.json()
        except ValueError:
            payload = {}
        return response.status_code, payload


class Command(BaseCommand):
    help = "Run the sign-in and role-based access self test on temporary data, then delete it."

    def handle(self, *args, **options):
        run = Run()
        handler = Collect()
        root = logging.getLogger()
        old_level = root.level
        root.addHandler(handler)
        root.setLevel(logging.DEBUG)
        cache.clear()
        quiet = logging.getLogger("django.request")
        quiet_level = quiet.level
        quiet.setLevel(logging.ERROR)
        # The model-routing checks describe private mode (the default). Pin it so a .env with
        # DOCUTRUST_AI_MODE=cloud gives the same result.
        old_mode = os.environ.get("DOCUTRUST_AI_MODE")
        os.environ["DOCUTRUST_AI_MODE"] = "private"
        try:
            with override_settings(
                EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
                ALLOWED_HOSTS=list(settings.ALLOWED_HOSTS) + ["testserver"],
                ORIGIN_SECRET="",  # in-process calls skip the website proxy, so the origin secret does not apply
            ):
                self.execute_tests(run)
        except Exception as exc:  # a crash is a failure, not an abort: cleanup still runs
            run.check("self test ran to the end", False, f"{type(exc).__name__}: {exc}"[:90])
        finally:
            if old_mode is None:
                os.environ.pop("DOCUTRUST_AI_MODE", None)
            else:
                os.environ["DOCUTRUST_AI_MODE"] = old_mode
            root.removeHandler(handler)
            root.setLevel(old_level)
            quiet.setLevel(quiet_level)
            self.cleanup(run)
            cache.clear()
        leaked = [s for s in run.secrets if any(s in line for line in handler.lines)]
        run.check("no passwords or tokens in logs", not leaked)
        self.report(run)

    # ------------------------------------------------------------ setup helpers
    ids = {}

    def E(self, local):
        """The sign-in name a test person ended up with (username@company.vercel.app)."""
        return self.ids.get(local) or f"{TAG}{local}@zztest-nobody.vercel.app"

    def signup(self, run, email, name, workspace, kind="organization", slug=None):
        local = email.split("@")[0]
        c = Client()
        payload = {"username": TAG + local, "password": PW, "display_name": name, "workspace_name": TAG + workspace, "account_type": kind}
        if kind == "organization":
            slug = slug or "zztest-" + re.sub(r"[^a-z0-9]+", "-", workspace.lower()).strip("-")
            payload.update(designation="Founder", company_slug=slug)
        status, data = run.call(c, "post", "auth/signup/", payload)
        if status == 201:
            self.ids[local] = f"{TAG}{local}@{slug or 'solo'}.vercel.app"
        return c, status

    def invite_join(self, run, owner, email, role, department=None, name="Invited"):
        local = email.split("@")[0]
        status, data = run.call(owner, "post", "invites/", {"username": TAG + local, "role": role, "department_id": department})
        if status != 201:
            return None, None, status
        self.ids[local] = data["invite"]["username"]
        token = data["invite_url"].split("token=")[1]
        run.secrets.add(token)
        c = Client()
        status, _ = run.call(c, "post", "auth/accept-invite/", {"token": token, "display_name": name, "password": PW})
        return c, token, status

    def created_join(self, run, admin, email, role, department=None, name="Created"):
        local = email.split("@")[0]
        status, data = run.call(admin, "post", "members/", {"username": TAG + local, "role": role, "department_id": department, "display_name": name})
        if status != 201:
            return None, None, status
        self.ids[local] = data["member"]["email"]
        temp = data["temp_password"]
        run.secrets.add(temp)
        c = Client()
        s1, _ = run.call(c, "post", "auth/login/", {"username": self.ids[local], "password": temp})
        return c, temp, (s1, data["member"]["id"])

    def upload(self, run, client, title, text, **fields):
        f = SimpleUploadedFile(title + ".txt", text.encode(), content_type="text/plain")
        return self._multipart(run, client, title, f, fields)

    def _multipart(self, run, client, title, f, fields):
        response = client.post(API + "documents/", {"file": f, "title": title, **fields}, **H)
        run.bodies.append(response.content.decode("utf-8", "ignore"))
        try:
            return response.status_code, response.json()
        except ValueError:
            return response.status_code, {}

    def doc_titles(self, run, client):
        status, data = run.call(client, "get", "documents/")
        return {d["title"] for d in data.get("documents", [])} if status == 200 else None

    # ------------------------------------------------------------ the tests
    def execute_tests(self, run):
        ck = run.check
        run.workspaces_before = list(Workspace.objects.values_list("pk", flat=True))
        os.environ["DOCUTRUST_EMBED_MODEL"] = ""  # the self test checks permissions, not the embedding model
        os.environ["DOCUTRUST_RATE_LIMITS"] = "off"  # it acts faster than any person; rate limits have their own tests
        os.environ.setdefault("DOCUTRUST_LIMIT_MEMBERS", "500")
        os.environ.setdefault("DOCUTRUST_LIMIT_DOCUMENTS_PER_MEMBER", "500")
        self.ids = {}
        owner, s = self.signup(run, "owner_a@example.com", "Owner A", "A")
        ck("sign-up creates a workspace and signs the owner in", s == 201 and run.call(owner, "get", "auth/me/")[1]["user"]["role"]["code"] == "owner")
        ck("second sign-up with the same company address is refused", self.signup(run, "dup@example.com", "Dup", "A2", slug="zztest-a")[1] == 409)
        ck("the same username in the same company is refused", self.signup(run, "owner_a@example.com", "Dup", "A", slug="zztest-a")[1] == 409)
        solo_client, _s = self.signup(run, "solo_a@example.com", "Solo A", "SoloA", kind="solo")
        _, solo = run.call(solo_client, "get", "auth/me/")
        ck("a solo sign-up is a solo workspace", solo["workspace"]["kind"] == "solo")
        ck("a solo account cannot open team rooms or announcements", all(run.call(solo_client, "get", p)[0] == 404 for p in ("rooms/", "announcements/", "attendance/", "invites/")))
        ck("an organization account can", all(run.call(owner, "get", p)[0] == 200 for p in ("rooms/", "announcements/")))
        org = {"username": TAG + "org_a", "company_slug": "zztest-orgco", "password": PW, "display_name": "Org A", "account_type": "organization",
               "workspace_name": TAG + "OrgCo", "designation": "Head of Operations", "website": "orgco.example.com", "expected_size": "25"}
        oc = Client()
        st, data = run.call(oc, "post", "auth/signup/", org)
        ck("organization sign-up stores company, role, website and size", st == 201 and data["workspace"]["kind"] == "organization")
        from workspace.models import Membership as _M, Workspace as _W
        w = _W.objects.get(name=TAG + "OrgCo")
        ck("organization details are saved", w.website == "https://orgco.example.com" and w.expected_size == 25 and _M.objects.get(workspace=w).designation == "Head of Operations")
        for label, change in [("an organization name", {"workspace_name": ""}), ("a valid website", {"website": "not a site"}), ("a sensible size", {"expected_size": "-3"}), ("a whole-number size", {"expected_size": "many"})]:
            st, _ = run.call(Client(), "post", "auth/signup/", {**org, "username": TAG + "org_bad", **change})
            ck(f"organization sign-up needs {label}", st == 400)
        st, _ = run.call(Client(), "post", "auth/signup/", {**org, "username": TAG + "org_opt", "company_slug": "zztest-orgopt", "workspace_name": TAG + "OrgOpt", "website": "", "expected_size": "", "designation": ""})
        ck("role, website and size are optional", st == 201)
        ck("unauthenticated request gets 401", run.call(Client(), "get", "documents/")[0] == 401)
        ck("signed-in POST without the CSRF header is refused", owner.post(API + "departments/", json.dumps({"name": "x"}), content_type="application/json").status_code == 401)

        _, sales = run.call(owner, "post", "departments/", {"name": "Sales"})
        _, fin = run.call(owner, "post", "departments/", {"name": "Finance"})
        sales_id, fin_id = sales["department"]["id"], fin["department"]["id"]

        admin, _, s = self.invite_join(run, owner, "admin@example.com", "admin", name="Admin")
        ck("invite flow: admin joins through an invite", s == 201 and admin is not None)
        mgr, temp, (s, mgr_id) = self.created_join(run, admin, "manager@example.com", "manager", sales_id, "Manager")
        ck("admin-created account gets a temporary password and is flagged", s == 200 and run.call(mgr, "get", "auth/me/")[1]["user"]["must_change_password"])
        ck("temporary-password account is blocked until the password changes", run.call(mgr, "get", "documents/")[0] == 403)
        s, _ = run.call(mgr, "post", "auth/change-password/", {"current": temp, "password": PW})
        ck("forced password change works and unblocks the account", s == 200 and run.call(mgr, "get", "documents/")[0] == 200)
        run.call(admin, "patch", f"members/{mgr_id}/", {"managed_department_ids": [sales_id]})
        sales_m, _, s = self.invite_join(run, owner, "sales@example.com", "member", sales_id, "Sales Member")
        fin_m, _, _ = self.invite_join(run, owner, "fin@example.com", "member", fin_id, "Finance Member")
        viewer, _, _ = self.invite_join(run, owner, "viewer@example.com", "viewer", sales_id, "Viewer")
        ids = {m["email"]: m["id"] for m in run.call(owner, "get", "members/")[1]["members"]}
        viewer_id, sales_mid, fin_mid = ids[self.E("viewer")], ids[self.E("sales")], ids[self.E("fin")]
        owner_id, admin_id = ids[self.E("owner_a")], ids[self.E("admin")]

        owner_b, _ = self.signup(run, "owner_b@example.com", "Owner B", "B")
        member_b, _, _ = self.invite_join(run, owner_b, "member_b@example.com", "member", None, "Member B")
        ck("workspace B has its own owner and member", member_b is not None)

        # documents
        self.upload(run, owner, "zz_test_everyone", "Company handbook: the quarterly zebrafruit policy applies to everyone.")
        self.upload(run, fin_m, "zz_test_fin_doc", "Finance ledger notes about quokkaberry budgets.", department_id=str(fin_id))
        self.upload(run, sales_m, "zz_test_sales_doc", "Sales playbook with narwhalmango pricing.", department_id=str(sales_id))
        self.upload(run, sales_m, "zz_test_private", "Private note about platypusplum salary.", access_mode="scope")
        self.upload(run, admin, "zz_test_shared", "Shared memo on okapiguava plans.", access_mode="scope",
                    grants=json.dumps({"roles": [], "departments": [], "personas": [viewer_id]}))
        s, _ = self._multipart(run, viewer, "zz_test_viewer_try", SimpleUploadedFile("v.txt", b"hello viewer upload"), {})
        ck("viewer cannot upload", s == 403)
        fin_seen = self.doc_titles(run, fin_m)
        ck("member sees everyone-visible and own-department documents", {"zz_test_everyone", "zz_test_fin_doc"} <= fin_seen)
        ck("member cannot see another department's or private documents", not ({"zz_test_sales_doc", "zz_test_private", "zz_test_shared"} & fin_seen))
        v_seen = self.doc_titles(run, viewer)
        ck("shared document is visible to the person it was shared with", "zz_test_shared" in v_seen and "zz_test_private" not in v_seen)
        mgr_seen = self.doc_titles(run, mgr)
        ck("manager sees own managed department but not other departments or private files", "zz_test_sales_doc" in mgr_seen and not ({"zz_test_fin_doc", "zz_test_private"} & mgr_seen))

        # cross-workspace isolation
        all_a = {"zz_test_everyone", "zz_test_fin_doc", "zz_test_sales_doc", "zz_test_private", "zz_test_shared"}
        b_seen = self.doc_titles(run, owner_b)
        ck("workspace B owner sees no workspace A documents", b_seen is not None and not (all_a & b_seen))
        doc_id = WorkspaceDocument.objects.filter(title="zz_test_everyone").values_list("pk", flat=True).first()
        ck("workspace B cannot open an A document or its file by id", run.call(owner_b, "get", f"documents/{doc_id}/")[0] in (404, 405) and run.call(owner_b, "get", f"documents/{doc_id}/file/")[0] == 404)
        s, data = run.call(owner_b, "get", "documents/?q=zebrafruit")
        ck("workspace B search returns no chunks from A", s == 200 and not data.get("results"))
        s, data = run.call(owner, "get", "documents/?q=zebrafruit")
        ck("workspace A search finds its own chunks", s == 200 and bool(data.get("results")))
        s, th = run.call(owner, "post", "chats/", {})
        thread_id = th.get("thread", {}).get("id")
        ck("workspace B cannot open an A chat", run.call(owner_b, "get", f"chats/{thread_id}/")[0] == 404)
        s, rooms = run.call(owner, "get", "rooms/")
        room_id = rooms["rooms"][0]["id"]
        run.call(owner, "post", f"rooms/{room_id}/messages/", {"content": "zz_test_ team message"})
        ck("workspace B cannot read an A room", run.call(owner_b, "get", f"rooms/{room_id}/messages/")[0] == 404)
        # Usage and limits
        s, u = run.call(owner_b, "get", "usage/")
        ck("owner sees the usage summary", s == 200 and {"limits", "totals", "daily", "top_askers"} <= set(u) and len(u["daily"]) == 14)
        ck("usage counts only this workspace", u["totals"]["documents"] == WorkspaceDocument.objects.filter(workspace__name=TAG + "B").count())
        ck("a member without the permission cannot open usage", run.call(member_b, "get", "usage/")[0] == 403)
        wb = Workspace.objects.get(name=TAG + "B")
        wb.limit_storage_mb = 1
        wb.save()
        s, d = self.upload(run, owner_b, "zz_test_big", "storage limit text " * 70000)
        ck("an upload over the storage limit is refused with a clear message", s == 400 and "storage limit" in json.dumps(d))
        wb.limit_storage_mb = None
        wb.limit_documents = WorkspaceDocument.objects.filter(workspace=wb).count() or 1
        wb.save()
        if not WorkspaceDocument.objects.filter(workspace=wb).exists():
            self.upload(run, owner_b, "zz_test_first", "first document text")
        s, d = self.upload(run, owner_b, "zz_test_second", "second document text")
        ck("an upload over the document limit is refused", s == 400 and "limit of" in json.dumps(d))
        wb.limit_documents = None
        wb.limit_questions_per_day = 1
        wb.save()
        _, tb = run.call(owner_b, "post", "chats/", {})
        from workspace.models import AIMessage, AIThread
        AIMessage.objects.create(thread=AIThread.objects.get(pk=tb["thread"]["id"]), kind="user", content="zz_test_ counted question")
        s, d = run.call(owner_b, "post", f"chats/{tb['thread']['id']}/messages/", {"question": "one more"})
        ck("a question over the daily limit is refused with 429", s == 429)
        # Ratings and response time
        th_b = AIThread.objects.get(pk=tb["thread"]["id"])
        answer = AIMessage.objects.create(thread=th_b, kind="assistant", content="zz_test_ answer", status="answered", response_ms=1200)
        user_msg = AIMessage.objects.filter(thread=th_b, kind="user").first()
        rate = lambda c, m, v: run.call(c, "post", f"chats/{th_b.pk}/messages/{m}/rating/", {"rating": v})
        s, d = rate(owner_b, answer.pk, 1)
        ck("an answer can be marked helpful", s == 200 and d["message"]["rating"] == 1 and d["message"]["response_ms"] == 1200)
        ck("an answer can be marked not helpful", rate(owner_b, answer.pk, -1)[1]["message"]["rating"] == -1)
        ck("an invalid rating is refused", rate(owner_b, answer.pk, 5)[0] == 400)
        ck("a question cannot be rated", rate(owner_b, user_msg.pk, 1)[0] == 404)
        ck("another person cannot rate someone else's answer", rate(member_b, answer.pk, 1)[0] == 404)
        ck("ratings are written to the audit log", AuditEvent.objects.filter(workspace=wb, event_type="chat.rate").exists())
        s, u = run.call(owner_b, "get", "usage/")
        ck("usage reports ratings and response time", u["totals"]["ratings"]["not_helpful"] == 1 and u["totals"]["response_ms"]["median"] == 1200)
        ck("a mark can be cleared", rate(owner_b, answer.pk, None)[1]["message"]["rating"] is None)
        # Streaming answers (the model is replaced by a stand-in so no provider is needed)
        from unittest import mock
        from workspace.meetings import tz as meetings_tz

        Workspace.objects.filter(pk=wb.pk).update(limit_questions_per_day=None)

        from workspace import providers as _providers

        def stream(client, question):
            r = client.post(API + f"chats/{th_b.pk}/messages/stream/", json.dumps({"question": question}), content_type="application/json", **H)
            raw = b"".join(r.streaming_content).decode() if getattr(r, "streaming", False) else r.content.decode()
            run.bodies.append(raw)
            events = [(blk.split("\n")[0][7:], json.loads(blk.split("\n")[1][6:])) for blk in raw.strip().split("\n\n") if blk.startswith("event:")]
            return r, events

        with mock.patch.object(_providers, "stream_answer", lambda *a, **k: iter(["First ", "document ", "text."])), mock.patch.object(_providers, "resolve_selection", lambda *a, **k: ("local", "stub", {})):
            r, ev = stream(owner_b, "What is in the first document text?")
        names = [n for n, _ in ev]
        done = next((d for n, d in ev if n == "done"), {})
        ck("a streamed answer sends start, tokens, then done", r.status_code == 200 and names[0] == "start" and names.count("token") == 3 and names[-1] == "done")
        reply = done.get("messages", [{}, {}])[1]
        ck("the streamed answer is stored whole with its timings", reply.get("content") == "First document text." and reply.get("first_token_ms") is not None and reply.get("response_ms") is not None)
        with mock.patch.object(_providers, "stream_answer", lambda *a, **k: iter(["I could not find that answer in your documents."])), mock.patch.object(_providers, "resolve_selection", lambda *a, **k: ("local", "stub", {})):
            _, ev = stream(owner_b, "What is in the first document text?")
        ck("a streamed refusal is stored as a refusal", next(d for n, d in ev if n == "done")["messages"][1]["status"] == "refused")

        def broken(*a, **k):
            raise _providers.ProviderFailure("The provider returned HTTP 500.")
            yield
        with mock.patch.object(_providers, "stream_answer", broken), mock.patch.object(_providers, "resolve_selection", lambda *a, **k: ("local", "stub", {})):
            _, ev = stream(owner_b, "What is in the first document text?")
        ck("a provider failure during streaming ends with an error event", ev[-1][0] == "error" and ev[-1][1]["status"] == 502)
        ck("another workspace cannot stream into this chat", owner.post(API + f"chats/{th_b.pk}/messages/stream/", json.dumps({"question": "x"}), content_type="application/json", **H).status_code == 404)
        # Meeting requests in chat
        from django.core import mail as _mail
        from workspace.models import Meeting

        def say(client, text):
            with mock.patch.object(_providers, "resolve_selection", lambda *a, **k: ("local", "stub", {})):
                return run.call(client, "post", f"chats/{th_b.pk}/messages/", {"question": text})

        # Sign-in names are not mailboxes, so mail goes only to a real contact email; give both people one for this part
        contacts = {self.E("member_b"): "zz_test_member_b@example.com", self.E("owner_b"): "zz_test_owner_b@example.com"}

        def set_contacts(on):
            for login, real in contacts.items():
                Membership.objects.filter(workspace=wb, email=real if not on else login).update(email=login if not on else real)

        set_contacts(True)
        _mail.outbox.clear()
        s, d = say(owner_b, "Schedule a meeting with Member B tomorrow at 3pm about the budget")
        reply = d["messages"][1]["content"] if s == 200 else ""
        m = Meeting.objects.filter(workspace=wb).first()
        ck("a meeting request in chat saves a meeting", s == 200 and m is not None and "Meeting scheduled" in reply)
        ck("the meeting has the right time and person", m is not None and m.starts_at.astimezone(meetings_tz()).hour == 15 and [p["name"] for p in m.participants] == ["Member B"])
        ck("the meeting is recorded as simulated without Google Calendar", m is not None and m.calendar_status == "simulated" and "not connected" in reply)
        ck("confirmation emails go to the people involved", any(contacts[self.E("member_b")] in x.to for x in _mail.outbox))
        ck("no email is addressed to a sign-in name", not any(a.endswith(".vercel.app") for x in _mail.outbox for a in x.to))
        set_contacts(False)
        ck("the meeting is written to the audit log", AuditEvent.objects.filter(workspace=wb, event_type="meeting.create").exists())
        before = Meeting.objects.filter(workspace=wb).count()
        s, d = say(owner_b, "Schedule a meeting with Member B")
        ck("a meeting request without a day or time asks for it and saves nothing", s == 200 and "Tell me the day and the time" in d["messages"][1]["content"] and Meeting.objects.filter(workspace=wb).count() == before)
        s, d = say(owner_b, "What is the meeting policy?")
        ck("a normal question about meetings creates no meeting", s == 200 and Meeting.objects.filter(workspace=wb).count() == before)
        # Moderation
        n_before = AIMessage.objects.filter(thread=th_b).count()
        s, d = say(owner_b, "my password is Summer2026! please remember it")
        ck("a chat message with a password is refused with a clear reason", s == 422 and "password" in d["error"] and d["flagged"] == ["a password or secret"])
        ck("a refused message is not saved", AIMessage.objects.filter(thread=th_b).count() == n_before)
        ev = AuditEvent.objects.filter(workspace=wb, event_type="moderation.flag").first()
        ck("the flag is audited with the kind but never the text", ev is not None and "Summer2026" not in json.dumps(ev.details))
        s, rooms_b = run.call(owner_b, "get", "rooms/")
        s, d = run.call(owner_b, "post", f"rooms/{rooms_b['rooms'][0]['id']}/messages/", {"content": "card 4111 1111 1111 1111"})
        ck("a team message with a card number is refused", s == 422 and "payment card" in d["error"])
        s, d = run.call(owner_b, "post", f"rooms/{rooms_b['rooms'][0]['id']}/messages/", {"content": "Lunch at 1pm, invoice 20260451 is paid"})
        ck("an ordinary team message still goes through", s == 201)
        # Editing messages, and the role shown beside each sender
        room_b_id = rooms_b["rooms"][0]["id"]
        edit_url = lambda mid: f"rooms/{room_b_id}/messages/{mid}/"
        s, d = run.call(member_b, "post", f"rooms/{room_b_id}/messages/", {"content": "meeting at 3pm teh budget"})
        mid = d["message"]["id"]
        ck("a message carries its sender's role", s == 201 and d["message"]["role"]["code"] == "member" and d["message"]["can_edit"] is True)
        s, d = run.call(member_b, "patch", edit_url(mid), {"content": "meeting at 3pm, the budget"})
        ck("people can edit their own message", s == 200 and d["message"]["content"] == "meeting at 3pm, the budget" and d["message"]["edited_at"])
        s, own = run.call(owner_b, "post", f"rooms/{room_b_id}/messages/", {"content": "Owner announcement"})
        oid = own["message"]["id"]
        ck("the Owner's message shows the Owner role", own["message"]["role"]["code"] == "owner")
        ck("a member cannot edit someone else's message", run.call(member_b, "patch", edit_url(oid), {"content": "hacked"})[0] == 403)
        s, seen = run.call(member_b, "get", f"rooms/{room_b_id}/messages/?after={oid}")
        ck("a member is told they cannot edit others' messages", next((m["can_edit"] for m in run.call(member_b, "get", f"rooms/{room_b_id}/messages/")[1]["messages"] if m["id"] == oid), None) is False)
        ck("the Owner cannot edit a member's message", run.call(owner_b, "patch", edit_url(mid), {"content": "meeting at 3pm, changed"})[0] == 403)
        ck("a member's message is not editable by anyone else, whatever the role", next((m["can_edit"] for m in run.call(owner_b, "get", f"rooms/{room_b_id}/messages/")[1]["messages"] if m["id"] == mid), None) is False)
        ck("an edit with a card number is refused", run.call(member_b, "patch", edit_url(mid), {"content": "card 4111 1111 1111 1111"})[0] == 422)
        ck("a message in another room's id space is not found", run.call(owner_b, "patch", f"rooms/{room_b_id}/messages/99999999/", {"content": "x"})[0] == 404)
        s, d = run.call(member_b, "get", f"rooms/{room_b_id}/messages/?after={oid}&edited_since=2020-01-01T00:00:00Z")
        ck("other people's screens can pick up an edit", s == 200 and any(m["id"] == mid and m["edited_at"] for m in d.get("edited", [])))
        edits = AuditEvent.objects.filter(workspace=wb, event_type="team.message.edit")
        ck("edits are audited and only ever by the author", edits.count() == 1 and not any(e.details["by_other"] for e in edits) and "review" not in json.dumps([e.details for e in edits]))
        # Deleting messages, and the unread counts
        _, mine = run.call(member_b, "post", f"rooms/{room_b_id}/messages/", {"content": "my own note to remove"})
        _, theirs = run.call(member_b, "post", f"rooms/{room_b_id}/messages/", {"content": "a lower role message"})
        ck("a message shows who can delete it", mine["message"]["can_delete"] is True and next((m["can_delete"] for m in run.call(owner_b, "get", f"rooms/{room_b_id}/messages/")[1]["messages"] if m["id"] == oid), None) is True)
        ck("a member cannot delete a higher role's message", run.call(member_b, "delete", edit_url(oid))[0] == 403)
        s, d = run.call(member_b, "delete", edit_url(mine["message"]["id"]))
        ck("people can delete their own message", s == 200 and d["message"]["deleted"] is True and d["message"]["content"] == "")
        s, d = run.call(owner_b, "delete", edit_url(theirs["message"]["id"]))
        ck("a higher role can delete a lower role's message", s == 200 and d["message"]["deleted"] and d["message"]["deleted_by"])
        ck("a deleted message cannot be edited or deleted again", run.call(member_b, "patch", edit_url(mine["message"]["id"]), {"content": "back"})[0] == 403 and run.call(owner_b, "delete", edit_url(mine["message"]["id"]))[0] == 403)
        s, d = run.call(member_b, "get", f"rooms/{room_b_id}/messages/?after={theirs['message']['id']}&edited_since=2020-01-01T00:00:00Z")
        ck("other screens pick up a deletion", any(m["id"] == theirs["message"]["id"] and m["deleted"] for m in d.get("edited", [])))
        ck("deletions are audited without the text", AuditEvent.objects.filter(workspace=wb, event_type="team.message.delete").count() == 2 and "lower role" not in json.dumps([e.details for e in AuditEvent.objects.filter(workspace=wb, event_type="team.message.delete")]))
        _, post_m = run.call(member_b, "post", f"rooms/{room_b_id}/messages/", {"content": "anyone seen the report"})
        owner_handle = Membership.objects.get(workspace=wb, email=self.E("owner_b")).username
        run.call(member_b, "post", f"rooms/{room_b_id}/messages/", {"content": f"@{owner_handle} please check the numbers"})
        ck("a message that @mentions someone is counted as a mention for them only", run.call(owner_b, "get", "rooms/unread/")[1]["mentions"] == 1 and run.call(member_b, "get", "rooms/unread/")[1]["mentions"] == 0)
        before = run.call(owner_b, "get", "rooms/unread/")[1]["unread"]
        ck("a new message from someone else counts as unread", before >= 1 and next(r["unread"] for r in run.call(owner_b, "get", "rooms/")[1]["rooms"] if r["id"] == room_b_id) >= 1)
        run.call(owner_b, "get", f"rooms/{room_b_id}/messages/")
        ck("opening the room clears its unread count", next(r["unread"] for r in run.call(owner_b, "get", "rooms/")[1]["rooms"] if r["id"] == room_b_id) == 0 and run.call(owner_b, "get", "rooms/unread/")[1]["unread"] == 0)
        # Attendance strikes and freezing
        from datetime import datetime as _dt, timezone as _tzm
        mb = Membership.objects.get(workspace=wb, email=self.E("member_b"))
        Membership.objects.filter(pk=mb.pk).update(created_at=_dt(2026, 1, 1, tzinfo=_tzm.utc))
        ck("a member cannot run the monthly evaluation", run.call(member_b, "post", "attendance/evaluate/", {"month": "2026-03"})[0] == 403)
        s, d = run.call(owner_b, "post", "attendance/evaluate/", {"month": "2026-03"})
        row = next((r for r in d.get("results", []) if r["id"] == mb.pk), {})
        ck("three or more absences in a month add one strike", s == 200 and row.get("strike_added") is True and row.get("strikes") == 1 and row["absences"] >= 3)
        ow = next((r for r in d["results"] if r["name"] != row.get("name") and not r["strike_added"]), None)
        ck("the Owner is never struck", Membership.objects.get(workspace=wb, role__code="owner").strikes == 0)
        s, d = run.call(owner_b, "post", "attendance/evaluate/", {"month": "2026-03"})
        row = next(r for r in d["results"] if r["id"] == mb.pk)
        ck("running the same month twice does not add a second strike", row["already_done"] is True and Membership.objects.get(pk=mb.pk).strikes == 1)
        run.call(owner_b, "post", "attendance/evaluate/", {"month": "2026-04"})
        s, d = run.call(owner_b, "post", "attendance/evaluate/", {"month": "2026-05"})
        row = next(r for r in d["results"] if r["id"] == mb.pk)
        ck("the third strike freezes the account", row["frozen"] is True and Membership.objects.get(pk=mb.pk).status == "frozen")
        ck("a frozen member's open session stops working", run.call(member_b, "get", "documents/")[0] == 401)
        s, d = run.call(Client(), "post", "auth/login/", {"username": self.E("member_b"), "password": PW})
        ck("a frozen member is told why when signing in", s == 403 and "frozen" in d["error"])
        s, d = run.call(owner_b, "post", f"members/{mb.pk}/reactivate/", {})
        mb.refresh_from_db()
        ck("an admin can restore a frozen account and the strikes reset", s == 200 and mb.status == "active" and mb.strikes == 0)
        s, d = run.call(Client(), "post", "auth/login/", {"username": self.E("member_b"), "password": PW})
        ck("a restored member can sign in again", s == 200)
        ck("the freeze and strikes are audited", AuditEvent.objects.filter(workspace=wb, event_type__in=["attendance.strike", "member.freeze"]).count() >= 4)
        qr = owner_b.get(API + "attendance/qr/", **H)
        ck("the workplace QR code is a PNG for admins only", qr.status_code == 200 and qr.content[:4] == b"\x89PNG" and run.call(member_b, "get", "attendance/qr/")[0] in (401, 403))
        # AI settings
        ck("a member cannot open AI settings", run.call(member_b, "get", "ai-settings/")[0] == 403)
        s, d = run.call(owner_b, "get", "ai-settings/")
        ck("an admin can read AI settings", s == 200 and d["allow_cloud"] is True and "catalog" in d)
        s, d = run.call(owner_b, "patch", "ai-settings/", {"allow_cloud": False})
        ck("cloud models can be turned off", s == 200 and d["allow_cloud"] is False)
        s, boot = run.call(owner_b, "get", "bootstrap/")
        ck("the model list then offers only local models", s == 200 and boot["models"]["providers"] and all(p["kind"] in ("local", "auto") for p in boot["models"]["providers"]) and boot["models"]["providers"][0]["id"] == "auto")
        s, d = run.call(owner_b, "post", f"chats/{th_b.pk}/messages/", {"question": "hello there friend", "provider": "gemini"})
        ck("asking a cloud model is refused while cloud is off", s == 403 and "workspace server only" in d["error"])
        ck("a cloud default cannot be chosen while cloud is off", run.call(owner_b, "patch", "ai-settings/", {"provider": "gemini"})[0] == 400)
        s, d = run.call(owner_b, "patch", "ai-settings/", {"allow_cloud": True, "provider": "local"})
        ck("the default provider can be set", s == 200 and d["provider"] == "local")
        # Model routing: documents never go to a cloud model, even when the Owner allows cloud and the person picks one
        s, d = run.call(owner_b, "post", f"chats/{th_b.pk}/messages/", {"question": "hello there friend", "provider": "gemini"})
        ck("a question about documents cannot be sent to a cloud model, even with cloud on", s == 403 and "workspace server only" in d["error"])
        ck("the refused attempt is audited", AuditEvent.objects.filter(workspace=wb, event_type="ai.cloud_blocked").exists())
        s, d = run.call(owner_b, "patch", "ai-settings/", {"cloud_tasks": ["doc_qa"]})
        ck("the Owner cannot allow cloud models for document questions", s == 400)
        s, d = run.call(owner_b, "patch", "ai-settings/", {"cloud_tasks": ["form_draft"], "priority": "speed"})
        ck("the Owner can allow a typed-text task and set the priority", s == 200 and d["cloud_tasks"] == ["form_draft"] and d["priority"] == "speed")
        ck("an unknown priority is refused", run.call(owner_b, "patch", "ai-settings/", {"priority": "yolo"})[0] == 400)
        s, d = run.call(owner_b, "post", "ai-settings/preview/", {"task": "form_draft", "text": "email ali@example.com about his salary"})
        ck("text with an email address stays on the server", s == 200 and d["cloud"] is False and "an email address" in d["found"])
        run.call(owner_b, "patch", "ai-settings/", {"cloud_tasks": [], "priority": "balanced"})
        ck("an unknown provider is refused", run.call(owner_b, "patch", "ai-settings/", {"provider": "skynet"})[0] == 400)
        ck("AI settings changes are audited", AuditEvent.objects.filter(workspace=wb, event_type="ai.settings.update").count() >= 2)
        # Document versions
        vdoc = WorkspaceDocument.objects.filter(workspace=wb).first()
        old_text = vdoc.chunks.first().text if vdoc.chunks.exists() else ""
        v2 = owner_b.post(API + f"documents/{vdoc.pk}/versions/", {"file": SimpleUploadedFile("revised.txt", b"zz_test_ revised handbook mentions quokkafruit rules"), "note": "second draft"}, **H)
        vd = v2.json() if v2.status_code == 201 else {}
        ck("a new version replaces the file and counts up", v2.status_code == 201 and vd["document"]["version"] == 2 and vd["document"]["filename"] == "revised.txt")
        s, vl = run.call(owner_b, "get", f"documents/{vdoc.pk}/versions/")
        ck("the version list keeps the earlier file", s == 200 and [v["number"] for v in vl["versions"]] == [2, 1] and vl["versions"][0]["current"] is True)
        s, found = run.call(owner_b, "get", "documents/?q=quokkafruit")
        ck("search uses the new version's text", s == 200 and bool(found.get("results")))
        old_file = owner_b.get(API + f"documents/{vdoc.pk}/versions/1/file/", **H)
        ck("an earlier version can still be downloaded", old_file.status_code == 200 and b"quokkafruit" not in b"".join(old_file.streaming_content))
        new_file = owner_b.get(API + f"documents/{vdoc.pk}/versions/2/file/", **H)
        ck("the current version downloads too", new_file.status_code == 200 and b"quokkafruit" in b"".join(new_file.streaming_content))
        ck("a member cannot upload a version of someone else's document", member_b.post(API + f"documents/{vdoc.pk}/versions/", {"file": SimpleUploadedFile("x.txt", b"hello hello")}, **H).status_code in (403, 404))
        ck("another workspace cannot read a version list or file", owner.get(API + f"documents/{vdoc.pk}/versions/", **H).status_code == 404 and owner.get(API + f"documents/{vdoc.pk}/versions/1/file/", **H).status_code == 404)
        ck("a version change is audited", AuditEvent.objects.filter(workspace=wb, event_type="document.version").exists())
        ck("a broken new version is refused and changes nothing", owner_b.post(API + f"documents/{vdoc.pk}/versions/", {"file": SimpleUploadedFile("bad.png", b"nope")}, **H).status_code == 400 and WorkspaceDocument.objects.get(pk=vdoc.pk).version_number == 2)
        # Sharing one document with a person in another company
        import datetime as _d
        from workspace.models import DocumentShare
        share_url = f"documents/{doc_id}/shares/"
        ck("someone without ownership cannot share a document", run.call(member_b, "post", share_url, {"email": self.E("owner_b")})[0] in (403, 404))
        ck("sharing with an unknown email is refused", run.call(owner, "post", share_url, {"email": self.E("nobody")})[0] == 400)
        ck("sharing with someone in the same workspace is refused", run.call(owner, "post", share_url, {"email": self.E("owner_a")})[0] == 400)
        ck("a past expiry date is refused", run.call(owner, "post", share_url, {"email": self.E("owner_b"), "expires_at": "2020-01-01"})[0] == 400)
        s, d = run.call(owner, "post", share_url, {"email": self.E("owner_b"), "expires_at": (_d.date.today() + _d.timedelta(days=30)).isoformat()})
        share_id = d.get("share", {}).get("id")
        ck("an owner shares a document with a person in another company", s == 201 and d["share"]["company"] == TAG + "B")
        ck("sharing twice with the same person is refused", run.call(owner, "post", share_url, {"email": self.E("owner_b")})[0] == 409)
        s, d = run.call(owner_b, "get", "shared/")
        ck("the recipient sees it under Shared with me", s == 200 and [x["id"] for x in d["documents"]] == [doc_id])
        ck("the recipient can download the shared file", owner_b.get(API + f"shared/{doc_id}/file/", **H).status_code == 200)
        ck("the shared document is not in the recipient's own library", doc_id not in {x["id"] for x in run.call(owner_b, "get", "documents/")[1]["documents"]})
        ck("the recipient cannot open or change it through the library", run.call(owner_b, "get", f"documents/{doc_id}/")[0] == 404 and run.call(owner_b, "delete", f"documents/{doc_id}/")[0] in (403, 404))
        other_a = WorkspaceDocument.objects.filter(workspace__name=TAG + "A").exclude(pk=doc_id).first()
        ck("nothing else from the sharer's workspace is reachable", other_a is None or owner_b.get(API + f"shared/{other_a.pk}/file/", **H).status_code == 404)
        ck("a different person in the recipient's workspace cannot use the share", run.call(member_b, "get", "shared/")[1]["documents"] == [] and member_b.get(API + f"shared/{doc_id}/file/", **H).status_code == 404)
        ck("a stranger's workspace cannot use the share", run.call(Client(), "get", "shared/")[0] == 401)
        with mock.patch.object(_providers, "stream_answer", lambda *a, **k: iter(["ok"])), mock.patch.object(_providers, "resolve_selection", lambda *a, **k: ("local", "stub", {})):
            _, ev = stream(owner_b, "zebrafruit")
        start = next((d for n, d in ev if n == "start"), {})
        ck("chat for the recipient can use the shared document", any(x["title"] == "zz_test_everyone" for x in start.get("sources", [])))
        ck("sharing is audited in the sharer's log", AuditEvent.objects.filter(event_type="share.create", workspace__name=TAG + "A").exists())
        ck("the recipient's download is audited in their own log", AuditEvent.objects.filter(event_type="share.download", workspace=wb).exists())
        s, d = run.call(owner, "delete", f"documents/{doc_id}/shares/{share_id}/")
        ck("the owner can stop sharing", s == 200)
        ck("after revoking, the list, the file and the chat all lose it", run.call(owner_b, "get", "shared/")[1]["documents"] == [] and owner_b.get(API + f"shared/{doc_id}/file/", **H).status_code == 404)
        with mock.patch.object(_providers, "stream_answer", lambda *a, **k: iter(["ok"])), mock.patch.object(_providers, "resolve_selection", lambda *a, **k: ("local", "stub", {})):
            _, ev = stream(owner_b, "zebrafruit")
        ck("chat no longer cites a revoked share", not any(x["title"] == "zz_test_everyone" for x in next((d for n, d in ev if n == "start"), {}).get("sources", [])))
        s, d = run.call(owner, "post", share_url, {"email": self.E("owner_b"), "expires_at": (_d.date.today() + _d.timedelta(days=1)).isoformat()})
        DocumentShare.objects.filter(pk=d["share"]["id"]).update(expires_at=_d.datetime.now(_d.timezone.utc) - _d.timedelta(hours=1))
        ck("an expired share stops working", run.call(owner_b, "get", "shared/")[1]["documents"] == [] and owner_b.get(API + f"shared/{doc_id}/file/", **H).status_code == 404)
        # Sharing with a company by its code
        DocumentShare.objects.filter(document_id=doc_id).update(revoked_at=_d.datetime.now(_d.timezone.utc))
        ck("every workspace has its own company code", wb.company_code and wb.company_code != Workspace.objects.get(name=TAG + "A").company_code)
        ck("an unknown company code is refused", run.call(owner, "post", share_url, {"company_code": "DT-NOPE00"})[0] == 400)
        ck("a company cannot share to its own code", run.call(owner, "post", share_url, {"company_code": Workspace.objects.get(name=TAG + "A").company_code})[0] == 400)
        ck("a code with the wrong person's email is refused", run.call(owner, "post", share_url, {"company_code": wb.company_code, "email": self.E("owner_a")})[0] == 400)
        s, d = run.call(owner, "post", share_url, {"company_code": wb.company_code.lower()})
        ck("a company code alone shares with that company's Owner", s == 201 and d["share"]["company_code"] == wb.company_code and d["share"]["recipient"] == "Owner B")
        ck("the Owner of that company sees it", doc_id in {x["id"] for x in run.call(owner_b, "get", "shared/")[1]["documents"]})
        run.call(owner, "delete", f"documents/{doc_id}/shares/{d['share']['id']}/")
        s, d = run.call(owner, "post", share_url, {"company_code": wb.company_code, "email": self.E("member_b")})
        ck("a code with a person's email shares with that person", s == 201 and d["share"]["recipient"] != "Owner B")
        run.call(owner, "delete", f"documents/{doc_id}/shares/{d['share']['id']}/")
        # The room meeting assistant
        from workspace.models import TeamMessage
        s, r = run.call(owner_b, "post", "rooms/", {"name": "zz_test_planning", "scope": "workspace", "meeting_assistant": True})
        plan_room_id = r["room"]["id"]
        ck("a room can turn the meeting assistant on", s == 201 and r["room"]["meeting_assistant"] is True)
        set_contacts(True)
        _mail.outbox.clear()
        post = lambda c, text, rid=plan_room_id: run.call(c, "post", f"rooms/{rid}/messages/", {"content": text})
        post(owner_b, "Can we meet tomorrow at 3pm about the budget?")
        ck("a proposal alone books nothing", not Meeting.objects.filter(room_id=plan_room_id).exists())
        post(member_b, "works for me")
        booked = Meeting.objects.filter(room_id=plan_room_id, source="room").first()
        ck("an agreement books the meeting", booked is not None and booked.starts_at.astimezone(meetings_tz()).hour == 15)
        ck("both people are on it", booked is not None and len(booked.participants) == 2)
        ck("the room is told what happened", TeamMessage.objects.filter(room_id=plan_room_id, sender=None, content__startswith="Meeting scheduled").exists())
        ck("confirmation emails were sent to the people", any(contacts[self.E("member_b")] in x.to for x in _mail.outbox) and any(contacts[self.E("owner_b")] in x.to for x in _mail.outbox))
        ck("the booking is audited without the message text", AuditEvent.objects.filter(workspace=wb, event_type="meeting.auto_create").exists())
        post(owner_b, "ok great")
        ck("more agreement does not book it twice", Meeting.objects.filter(room_id=plan_room_id, cancelled_at=None).count() == 1)
        post(member_b, "Actually let's cancel the meeting")
        ck("asking to cancel cancels it and says so", Meeting.objects.filter(room_id=plan_room_id, cancelled_at__isnull=False).count() == 1 and TeamMessage.objects.filter(room_id=plan_room_id, sender=None, content__startswith="Meeting cancelled").exists())
        general = run.call(owner_b, "get", "rooms/")[1]["rooms"][0]["id"]
        before = Meeting.objects.filter(workspace=wb).count()
        post(owner_b, "Can we meet tomorrow at 4pm about hiring?", general)
        post(member_b, "works for me", general)
        ck("a room with the assistant off is never read", Meeting.objects.filter(workspace=wb).count() == before)
        ck("a member cannot turn the assistant on in a room they did not create", run.call(member_b, "patch", f"rooms/{plan_room_id}/", {"meeting_assistant": False})[0] == 403)
        set_contacts(False)
        # Audit filters and CSV export
        r = owner_b.get(API + "audit/export/", **H)
        text = r.content.decode()
        ck("the audit log exports as CSV with a header and rows", r.status_code == 200 and r["Content-Type"].startswith("text/csv") and text.startswith("sequence,time_utc,person") and text.count("\n") > 3)
        ck("the export only holds this workspace's rows", "owner_a@example.com" not in text and "Owner A" not in text)
        ck("a member without audit access cannot export", member_b.get(API + "audit/export/", **H).status_code == 403)
        ck("the export is itself recorded", AuditEvent.objects.filter(workspace=wb, event_type="audit.export").exists())
        s, d = run.call(owner_b, "get", "audit/?q=zz_test_&from=2999-01-01")
        ck("a date filter in the future returns nothing", s == 200 and d["events"] == [])
        s, d = run.call(owner_b, "get", "audit/?type=document.upload")
        ck("the type filter returns only that kind", s == 200 and d["events"] and all(e["event_type"].startswith("document.upload") for e in d["events"]))
        ck("a bad date is refused", run.call(owner_b, "get", "audit/?from=yesterday")[0] == 400)
        from workspace.views import _safe_cell
        ck("spreadsheet formulas in the export are defused", _safe_cell("=HYPERLINK(1)") == "'=HYPERLINK(1)" and _safe_cell("Ada") == "Ada")
        wb.limit_questions_per_day = None
        wb.save()
        # PowerPoint upload is read slide by slide
        import io as _io, zipfile as _zip
        _buf = _io.BytesIO()
        with _zip.ZipFile(_buf, "w") as _z:
            _z.writestr("ppt/slides/slide1.xml", '<p:sld xmlns:p="p" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"><a:p><a:t>zz_test_ quarterly roadmap slide</a:t></a:p></p:sld>')
        s, d = self._multipart(run, owner_b, "zz_test_deck", SimpleUploadedFile("deck.pptx", _buf.getvalue()), {})
        ck("a PowerPoint file uploads and is indexed", s == 201 and d["document"]["chunk_count"] == 1)
        s, d = self._multipart(run, owner_b, "zz_test_fakeimg", SimpleUploadedFile("x.png", b"not an image"), {})
        ck("a broken image is refused with a message, not a crash", s == 400 and d.get("error"))
        # Personal activity
        s, mine = run.call(member_b, "get", "activity/")
        ck("every member can open their own activity", s == 200 and "events" in mine)
        ck("my activity holds only my own actions", len({e["actor_id"] for e in mine["events"]}) <= 1)
        s, owner_acts = run.call(owner_b, "get", "activity/")
        ck("my activity never shows other people's actions", s == 200 and owner_acts["events"] and not ({e["sequence"] for e in mine["events"]} & {e["sequence"] for e in owner_acts["events"]}))
        ck("a member cannot open the member timeline of someone else", run.call(member_b, "get", f"audit/users/{Membership.objects.filter(workspace=wb, role__code='owner').first().pk}/")[0] == 403)
        # Workspace details and deletion (on a throwaway workspace)
        _c, _s = self.signup(run, "owner_del@example.com", "Owner Del", "Del")
        s, d = run.call(_c, "get", "settings/")
        ck("the owner reads the workspace details", s == 200 and d["can_manage"] is True and d["kind"] == "organization")
        s, d = run.call(_c, "patch", "settings/", {"website": "del.example.com", "expected_size": "12"})
        ck("the owner edits website and size", s == 200 and d["website"] == "https://del.example.com" and d["expected_size"] == 12)
        ck("a bad website is refused when editing", run.call(_c, "patch", "settings/", {"website": "not a site"})[0] == 400)
        ck("a member can read but not edit the workspace", run.call(member_b, "get", "settings/")[1]["can_manage"] is False and run.call(member_b, "patch", "settings/", {"name": "x"})[0] == 403)
        ck("a member cannot delete the workspace", run.call(member_b, "delete", "settings/", {"confirm_name": "x", "password": PW})[0] == 403)
        ck("delete needs the exact workspace name", run.call(_c, "delete", "settings/", {"confirm_name": "wrong", "password": PW})[0] == 400)
        ck("delete needs the right password", run.call(_c, "delete", "settings/", {"confirm_name": TAG + "Del", "password": "nope-nope-nope"})[0] == 403)
        s, d = run.call(_c, "delete", "settings/", {"confirm_name": TAG + "Del", "password": PW})
        ck("the owner can delete the workspace after confirming", s == 200 and d.get("deleted") is True and not Workspace.objects.filter(name=TAG + "Del").exists())
        ck("the deleted owner's session no longer works", run.call(_c, "get", "auth/me/")[0] == 401)
        ck("the deleted owner's account is gone", not Membership.objects.filter(email=self.E("owner_del")).exists())
        # Re-indexing
        doc_b = WorkspaceDocument.objects.filter(workspace=wb).first()
        s, d = run.call(owner_b, "get", f"documents/{doc_b.pk}/")
        ck("a fresh document is not flagged for re-indexing", s == 200 and d["document"]["index_note"] == "")
        WorkspaceDocument.objects.filter(pk=doc_b.pk).update(index_signature="chunks:500/80|embed:keyword")
        s, d = run.call(owner_b, "get", f"documents/{doc_b.pk}/")
        ck("a document built with other settings is flagged and says why", "passage size changed" in d["document"]["index_note"])
        ck("a member cannot re-index someone else's document", run.call(member_b, "post", f"documents/{doc_b.pk}/reindex/", {})[0] in (403, 404))
        s, d = run.call(owner_b, "post", f"documents/{doc_b.pk}/reindex/", {})
        ck("the owner can re-index one document", s == 200 and d["document"]["index_note"] == "" and d["chunks"] > 0)
        ck("re-indexing is written to the audit log", AuditEvent.objects.filter(workspace=wb, event_type="document.reindex", object_id=str(doc_b.pk)).exists())
        WorkspaceDocument.objects.filter(pk=doc_b.pk).update(index_signature="chunks:900/150|embed:other-model")
        ck("a member cannot re-index everything", run.call(member_b, "post", "documents/reindex/", {})[0] == 403)
        s, d = run.call(owner_b, "post", "documents/reindex/", {})
        ck("re-index all rebuilds the out-of-date documents", s == 200 and d["reindexed"] >= 1 and d["failed"] == [])
        s, d = run.call(owner_b, "post", "documents/reindex/", {})
        ck("re-index all skips documents that are current", s == 200 and d["reindexed"] == 0)
        s, audit_b = run.call(owner_b, "get", "audit/?limit=200")
        text_b = json.dumps(audit_b)
        ck("workspace B audit holds no A events", s == 200 and "Owner A" not in text_b and TAG + "owner_a" not in text_b)
        members_b = {m["email"] for m in run.call(owner_b, "get", "members/")[1]["members"]}
        ck("workspace B member list holds no A people", not any("owner_a" in e or "admin@" in e for e in members_b))
        ck("workspace B cannot touch an A member", run.call(owner_b, "patch", f"members/{sales_mid}/", {"role": "viewer"})[0] == 404)

        # role rules
        ck("viewer cannot post in a room", run.call(viewer, "post", f"rooms/{room_id}/messages/", {"content": "hi"})[0] == 403)
        ck("manager cannot promote a member above their own role", run.call(mgr, "patch", f"members/{sales_mid}/", {"role": "admin"})[0] == 403)
        ck("manager cannot invite above their own role", run.call(mgr, "post", "invites/", {"username": TAG + "x", "role": "admin", "department_id": sales_id})[0] == 403)
        ck("manager cannot touch another department's member", run.call(mgr, "patch", f"members/{fin_mid}/", {"role": "viewer"})[0] == 403)
        ck("manager cannot deactivate another department's member", run.call(mgr, "post", f"members/{fin_mid}/deactivate/")[0] == 403)
        ck("manager cannot invite into another department", run.call(mgr, "post", "invites/", {"username": TAG + "y", "role": "member", "department_id": fin_id})[0] == 403)
        ck("manager can manage their own department", run.call(mgr, "patch", f"members/{sales_mid}/", {"display_name": "Sales Member 2"})[0] == 200)
        ck("manager cannot edit roles", run.call(mgr, "post", "roles/", {"name": "Sneaky", "permissions": []})[0] == 403)
        ck("member cannot invite or manage members", run.call(sales_m, "post", "invites/", {"username": TAG + "z", "role": "viewer"})[0] == 403)
        ck("admin cannot grant the Owner role", run.call(admin, "patch", f"members/{sales_mid}/", {"role": "owner"})[0] == 403)
        ck("admin cannot demote the last owner", run.call(admin, "patch", f"members/{owner_id}/", {"role": "member"})[0] == 403)
        ck("admin cannot deactivate the owner", run.call(admin, "post", f"members/{owner_id}/deactivate/")[0] == 403)
        ck("owner cannot deactivate themselves", run.call(owner, "post", f"members/{owner_id}/deactivate/")[0] == 403)
        ck("admin cannot demote or deactivate themselves", run.call(admin, "post", f"members/{admin_id}/deactivate/")[0] == 403)

        # invites
        cache.clear()
        s, data = run.call(owner, "post", "invites/", {"username": TAG + "exp", "role": "member"})
        tok_exp = data["invite_url"].split("token=")[1]
        Invite.objects.filter(email=data["invite"]["username"]).update(expires_at=timezone.now() - timedelta(hours=1))
        ck("expired invite fails", run.call(Client(), "post", "auth/accept-invite/", {"token": tok_exp, "display_name": "E", "password": PW})[0] == 400)
        s, data = run.call(owner, "post", "invites/", {"username": TAG + "rev", "role": "member"})
        tok_rev, inv_id = data["invite_url"].split("token=")[1], data["invite"]["id"]
        run.call(owner, "post", f"invites/{inv_id}/revoke/")
        ck("revoked invite fails", run.call(Client(), "post", "auth/accept-invite/", {"token": tok_rev, "display_name": "R", "password": PW})[0] == 400)
        s, data = run.call(owner, "post", "invites/", {"username": TAG + "once", "role": "member"})
        tok_once = data["invite_url"].split("token=")[1]
        first = run.call(Client(), "post", "auth/accept-invite/", {"token": tok_once, "display_name": "O", "password": PW})[0]
        second = run.call(Client(), "post", "auth/accept-invite/", {"token": tok_once, "display_name": "O", "password": PW})[0]
        ck("used invite fails the second time", first == 201 and second == 400)
        ck("invite token is stored hashed", not Invite.objects.filter(token_hash=tok_once).exists() and Invite.objects.filter(token_hash=authn.hash_token(tok_once)).exists())
        ck("invite list never shows tokens", "token" not in json.dumps(run.call(owner, "get", "invites/")[1]))

        # sessions
        cache.clear()
        s, _ = run.call(Client(), "post", "auth/login/", {"username": self.E("nobody"), "password": "wrong-password-1"})
        s2, d2 = run.call(Client(), "post", "auth/login/", {"username": self.E("owner_a"), "password": "wrong-password-1"})
        s1, d1 = run.call(Client(), "post", "auth/login/", {"username": self.E("nobody"), "password": "wrong-password-1"})
        ck("wrong email and wrong password give the same error", s1 == s2 == 401 and d1 == d2)
        rc = Client()
        run.call(rc, "post", "auth/login/", {"username": self.E("owner_a"), "password": PW})
        old = rc.cookies[authn.REFRESH_COOKIE].value
        s, _ = run.call(rc, "post", "auth/refresh/")
        new = rc.cookies[authn.REFRESH_COOKIE].value
        ck("refresh token rotates on use", s == 200 and old != new)
        replay = Client()
        replay.cookies[authn.REFRESH_COOKIE] = old
        ck("a used refresh token is rejected", run.call(replay, "post", "auth/refresh/")[0] == 401)
        ck("replaying it also revokes the new token (family)", run.call(rc, "post", "auth/refresh/")[0] == 401)
        run.call(rc, "post", "auth/login/", {"username": self.E("owner_a"), "password": PW})
        run.call(rc, "post", "auth/logout/")
        ck("logout ends the session", run.call(rc, "get", "auth/me/")[0] == 401)

        # deactivation
        victim = Client()
        run.call(victim, "post", "auth/login/", {"username": self.E("sales"), "password": PW})
        stale = victim.cookies[authn.REFRESH_COOKIE].value
        ck("admin can deactivate a member", run.call(admin, "post", f"members/{sales_mid}/deactivate/")[0] == 200)
        ck("deactivated user cannot log in", run.call(Client(), "post", "auth/login/", {"username": self.E("sales"), "password": PW})[0] == 401)
        ck("deactivated user cannot refresh", run.call(victim, "post", "auth/refresh/")[0] == 401)
        stale_client = Client()
        stale_client.cookies[authn.REFRESH_COOKIE] = stale
        ck("deactivated user's old session is dead", run.call(victim, "get", "auth/me/")[0] == 401)
        run.call(admin, "post", f"members/{sales_mid}/reactivate/")

        # reset
        cache.clear()
        mail.outbox.clear()
        ck("forgot-password answers the same for unknown emails", run.call(Client(), "post", "auth/forgot/", {"username": self.E("ghost")})[1] == {"ok": True})
        run.call(Client(), "post", "auth/forgot/", {"username": self.E("fin")})
        msg = next((m for m in mail.outbox if self.E("fin") in m.to), None)
        reset_token = re.search(r"token=([\w-]+)", msg.body).group(1) if msg else ""
        run.secrets.add(reset_token)
        new_pw = "Zz-Reset-Pass-4482"
        run.secrets.add(new_pw)
        ck("reset token works once", run.call(Client(), "post", "auth/reset/", {"token": reset_token, "password": new_pw})[0] == 200
           and run.call(Client(), "post", "auth/reset/", {"token": reset_token, "password": new_pw})[0] == 400)
        ck("new password works and old one does not", run.call(Client(), "post", "auth/login/", {"username": self.E("fin"), "password": new_pw})[0] == 200
           and run.call(Client(), "post", "auth/login/", {"username": self.E("fin"), "password": PW})[0] == 401)
        ck("old session dies after a reset", run.call(fin_m, "get", "auth/me/")[0] in (401,))

        # rate limit
        cache.clear()
        codes = [run.call(Client(), "post", "auth/login/", {"username": self.E("limit"), "password": "bad-password-9"})[0] for _ in range(7)]
        ck("login rate limit triggers", 429 in codes and codes[0] == 401, str(codes))
        cache.clear()

        # audit
        for name, ws in (("A", Workspace.objects.filter(name=TAG + "A").first()), ("B", Workspace.objects.filter(name=TAG + "B").first())):
            valid, count, _bad, _head = verify_chain(ws.pk)
            ck(f"audit chain verifies for workspace {name}", valid and count > 0, f"{count} events")
        wsa = Workspace.objects.get(name=TAG + "A")
        kinds = set(AuditEvent.objects.filter(workspace=wsa).values_list("event_type", flat=True))
        wanted = {"auth.signup", "auth.login", "auth.login.fail", "invite.create", "invite.accept", "invite.revoke", "member.create",
                  "member.deactivate", "auth.password.change", "auth.password.reset"}
        ck("audit chain holds the auth events", wanted <= kinds, "missing: " + ", ".join(sorted(wanted - kinds)) if wanted - kinds else "")
        details = " ".join(json.dumps(d) for d in AuditEvent.objects.filter(workspace=wsa).values_list("details", flat=True))
        ck("audit details hold no passwords or tokens", not any(sec in details for sec in run.secrets | {PW}))

        # responses
        allbodies = "\n".join(run.bodies)
        run.secrets.add(PW)
        bodies_wo_issue = "\n".join(b for b in run.bodies if "invite_url" not in b and "temp_password" not in b)
        ck("no passwords or tokens in responses (outside one-time issue)", not any(sec in bodies_wo_issue for sec in run.secrets) and "token_hash" not in allbodies and '"password"' not in allbodies)

    # ------------------------------------------------------------ cleanup and report
    def cleanup(self, run):
        for ws in Workspace.objects.filter(name__startswith=TAG):
            purge_workspace(ws)
        User = get_user_model()
        User.objects.filter(username__startswith=TAG).delete()
        left = (
            Workspace.objects.filter(name__startswith=TAG).count()
            + User.objects.filter(username__startswith=TAG).count()
            + Membership.objects.filter(email__startswith=TAG).count()
            + Invite.objects.filter(email__startswith=TAG).count()
            + WorkspaceDocument.objects.filter(title__startswith=TAG).count()
        )
        run.check("all zz_test_ data deleted (0 rows left)", left == 0, f"{left} left")
        others = Workspace.objects.exclude(pk__in=getattr(run, "workspaces_before", [])).count()  # a real workspace that existed before the run is not leftover
        run.check("only permanent data remains", others == 0, f"{others} other workspaces")

    def report(self, run):
        width = max(len(n) for n, _, _ in run.rows)
        self.stdout.write("")
        for name, ok, note in run.rows:
            self.stdout.write(f"{'PASS' if ok else 'FAIL'}  {name.ljust(width)}  {note}".rstrip())
        failed = [r for r in run.rows if not r[1]]
        self.stdout.write(f"\n{len(run.rows) - len(failed)} passed, {len(failed)} failed")
