"""End-to-end check of sign-in, workspaces and role rules on throw-away data tagged "zz_test_"."""

import json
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
        try:
            with override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend", ALLOWED_HOSTS=list(settings.ALLOWED_HOSTS) + ["testserver"]):
                self.execute_tests(run)
        except Exception as exc:  # a crash is a failure, not an abort: cleanup still runs
            run.check("self test ran to the end", False, f"{type(exc).__name__}: {exc}"[:90])
        finally:
            root.removeHandler(handler)
            root.setLevel(old_level)
            quiet.setLevel(quiet_level)
            self.cleanup(run)
            cache.clear()
        leaked = [s for s in run.secrets if any(s in line for line in handler.lines)]
        run.check("no passwords or tokens in logs", not leaked)
        self.report(run)

    # ------------------------------------------------------------ setup helpers
    def signup(self, run, email, name, workspace):
        c = Client()
        status, data = run.call(c, "post", "auth/signup/", {"email": TAG + email, "password": PW, "display_name": name, "workspace_name": TAG + workspace})
        return c, status

    def invite_join(self, run, owner, email, role, department=None, name="Invited"):
        status, data = run.call(owner, "post", "invites/", {"email": TAG + email, "role": role, "department_id": department})
        if status != 201:
            return None, None, status
        token = data["invite_url"].split("token=")[1]
        run.secrets.add(token)
        c = Client()
        status, _ = run.call(c, "post", "auth/accept-invite/", {"token": token, "display_name": name, "password": PW})
        return c, token, status

    def created_join(self, run, admin, email, role, department=None, name="Created"):
        status, data = run.call(admin, "post", "members/", {"email": TAG + email, "role": role, "department_id": department, "display_name": name})
        if status != 201:
            return None, None, status
        temp = data["temp_password"]
        run.secrets.add(temp)
        c = Client()
        s1, _ = run.call(c, "post", "auth/login/", {"email": TAG + email, "password": temp})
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
        owner, s = self.signup(run, "owner_a@example.com", "Owner A", "A")
        ck("sign-up creates a workspace and signs the owner in", s == 201 and run.call(owner, "get", "auth/me/")[1]["user"]["role"]["code"] == "owner")
        ck("second sign-up with the same email is refused", self.signup(run, "owner_a@example.com", "Dup", "A2")[1] == 409)
        _, solo = run.call(owner, "get", "auth/me/")
        ck("a solo sign-up is a solo workspace", solo["workspace"]["kind"] == "solo")
        org = {"email": TAG + "org_a@example.com", "password": PW, "display_name": "Org A", "account_type": "organization",
               "workspace_name": TAG + "OrgCo", "designation": "Head of Operations", "website": "orgco.example.com", "expected_size": "25"}
        oc = Client()
        st, data = run.call(oc, "post", "auth/signup/", org)
        ck("organization sign-up stores company, role, website and size", st == 201 and data["workspace"]["kind"] == "organization")
        from workspace.models import Membership as _M, Workspace as _W
        w = _W.objects.get(name=TAG + "OrgCo")
        ck("organization details are saved", w.website == "https://orgco.example.com" and w.expected_size == 25 and _M.objects.get(workspace=w).designation == "Head of Operations")
        for label, change in [("a role", {"designation": ""}), ("an organization name", {"workspace_name": ""}), ("a valid website", {"website": "not a site"}), ("a sensible size", {"expected_size": "-3"}), ("a whole-number size", {"expected_size": "many"})]:
            st, _ = run.call(Client(), "post", "auth/signup/", {**org, "email": TAG + "org_bad@example.com", **change})
            ck(f"organization sign-up needs {label}", st == 400)
        st, _ = run.call(Client(), "post", "auth/signup/", {**org, "email": TAG + "org_opt@example.com", "workspace_name": TAG + "OrgOpt", "website": "", "expected_size": ""})
        ck("website and size are optional", st == 201)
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
        viewer_id, sales_mid, fin_mid = ids[TAG + "viewer@example.com"], ids[TAG + "sales@example.com"], ids[TAG + "fin@example.com"]
        owner_id, admin_id = ids[TAG + "owner_a@example.com"], ids[TAG + "admin@example.com"]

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
        s, audit_b = run.call(owner_b, "get", "audit/?limit=200")
        text_b = json.dumps(audit_b)
        ck("workspace B audit holds no A events", s == 200 and "Owner A" not in text_b and TAG + "owner_a" not in text_b)
        members_b = {m["email"] for m in run.call(owner_b, "get", "members/")[1]["members"]}
        ck("workspace B member list holds no A people", not any("owner_a" in e or "admin@" in e for e in members_b))
        ck("workspace B cannot touch an A member", run.call(owner_b, "patch", f"members/{sales_mid}/", {"role": "viewer"})[0] == 404)

        # role rules
        ck("viewer cannot post in a room", run.call(viewer, "post", f"rooms/{room_id}/messages/", {"content": "hi"})[0] == 403)
        ck("manager cannot promote a member above their own role", run.call(mgr, "patch", f"members/{sales_mid}/", {"role": "admin"})[0] == 403)
        ck("manager cannot invite above their own role", run.call(mgr, "post", "invites/", {"email": TAG + "x@example.com", "role": "admin", "department_id": sales_id})[0] == 403)
        ck("manager cannot touch another department's member", run.call(mgr, "patch", f"members/{fin_mid}/", {"role": "viewer"})[0] == 403)
        ck("manager cannot deactivate another department's member", run.call(mgr, "post", f"members/{fin_mid}/deactivate/")[0] == 403)
        ck("manager cannot invite into another department", run.call(mgr, "post", "invites/", {"email": TAG + "y@example.com", "role": "member", "department_id": fin_id})[0] == 403)
        ck("manager can manage their own department", run.call(mgr, "patch", f"members/{sales_mid}/", {"display_name": "Sales Member 2"})[0] == 200)
        ck("manager cannot edit roles", run.call(mgr, "post", "roles/", {"name": "Sneaky", "permissions": []})[0] == 403)
        ck("member cannot invite or manage members", run.call(sales_m, "post", "invites/", {"email": TAG + "z@example.com", "role": "viewer"})[0] == 403)
        ck("admin cannot grant the Owner role", run.call(admin, "patch", f"members/{sales_mid}/", {"role": "owner"})[0] == 403)
        ck("admin cannot demote the last owner", run.call(admin, "patch", f"members/{owner_id}/", {"role": "member"})[0] == 403)
        ck("admin cannot deactivate the owner", run.call(admin, "post", f"members/{owner_id}/deactivate/")[0] == 403)
        ck("owner cannot deactivate themselves", run.call(owner, "post", f"members/{owner_id}/deactivate/")[0] == 403)
        ck("admin cannot demote or deactivate themselves", run.call(admin, "post", f"members/{admin_id}/deactivate/")[0] == 403)

        # invites
        cache.clear()
        s, data = run.call(owner, "post", "invites/", {"email": TAG + "exp@example.com", "role": "member"})
        tok_exp = data["invite_url"].split("token=")[1]
        Invite.objects.filter(email=TAG + "exp@example.com").update(expires_at=timezone.now() - timedelta(hours=1))
        ck("expired invite fails", run.call(Client(), "post", "auth/accept-invite/", {"token": tok_exp, "display_name": "E", "password": PW})[0] == 400)
        s, data = run.call(owner, "post", "invites/", {"email": TAG + "rev@example.com", "role": "member"})
        tok_rev, inv_id = data["invite_url"].split("token=")[1], data["invite"]["id"]
        run.call(owner, "post", f"invites/{inv_id}/revoke/")
        ck("revoked invite fails", run.call(Client(), "post", "auth/accept-invite/", {"token": tok_rev, "display_name": "R", "password": PW})[0] == 400)
        s, data = run.call(owner, "post", "invites/", {"email": TAG + "once@example.com", "role": "member"})
        tok_once = data["invite_url"].split("token=")[1]
        first = run.call(Client(), "post", "auth/accept-invite/", {"token": tok_once, "display_name": "O", "password": PW})[0]
        second = run.call(Client(), "post", "auth/accept-invite/", {"token": tok_once, "display_name": "O", "password": PW})[0]
        ck("used invite fails the second time", first == 201 and second == 400)
        ck("invite token is stored hashed", not Invite.objects.filter(token_hash=tok_once).exists() and Invite.objects.filter(token_hash=authn.hash_token(tok_once)).exists())
        ck("invite list never shows tokens", "token" not in json.dumps(run.call(owner, "get", "invites/")[1]))

        # sessions
        cache.clear()
        s, _ = run.call(Client(), "post", "auth/login/", {"email": TAG + "nobody@example.com", "password": "wrong-password-1"})
        s2, d2 = run.call(Client(), "post", "auth/login/", {"email": TAG + "owner_a@example.com", "password": "wrong-password-1"})
        s1, d1 = run.call(Client(), "post", "auth/login/", {"email": TAG + "nobody@example.com", "password": "wrong-password-1"})
        ck("wrong email and wrong password give the same error", s1 == s2 == 401 and d1 == d2)
        rc = Client()
        run.call(rc, "post", "auth/login/", {"email": TAG + "owner_a@example.com", "password": PW})
        old = rc.cookies[authn.REFRESH_COOKIE].value
        s, _ = run.call(rc, "post", "auth/refresh/")
        new = rc.cookies[authn.REFRESH_COOKIE].value
        ck("refresh token rotates on use", s == 200 and old != new)
        replay = Client()
        replay.cookies[authn.REFRESH_COOKIE] = old
        ck("a used refresh token is rejected", run.call(replay, "post", "auth/refresh/")[0] == 401)
        ck("replaying it also revokes the new token (family)", run.call(rc, "post", "auth/refresh/")[0] == 401)
        run.call(rc, "post", "auth/login/", {"email": TAG + "owner_a@example.com", "password": PW})
        run.call(rc, "post", "auth/logout/")
        ck("logout ends the session", run.call(rc, "get", "auth/me/")[0] == 401)

        # deactivation
        victim = Client()
        run.call(victim, "post", "auth/login/", {"email": TAG + "sales@example.com", "password": PW})
        stale = victim.cookies[authn.REFRESH_COOKIE].value
        ck("admin can deactivate a member", run.call(admin, "post", f"members/{sales_mid}/deactivate/")[0] == 200)
        ck("deactivated user cannot log in", run.call(Client(), "post", "auth/login/", {"email": TAG + "sales@example.com", "password": PW})[0] == 401)
        ck("deactivated user cannot refresh", run.call(victim, "post", "auth/refresh/")[0] == 401)
        stale_client = Client()
        stale_client.cookies[authn.REFRESH_COOKIE] = stale
        ck("deactivated user's old session is dead", run.call(victim, "get", "auth/me/")[0] == 401)
        run.call(admin, "post", f"members/{sales_mid}/reactivate/")

        # reset
        cache.clear()
        mail.outbox.clear()
        ck("forgot-password answers the same for unknown emails", run.call(Client(), "post", "auth/forgot/", {"email": TAG + "ghost@example.com"})[1] == {"ok": True})
        run.call(Client(), "post", "auth/forgot/", {"email": TAG + "fin@example.com"})
        msg = next((m for m in mail.outbox if TAG + "fin@example.com" in m.to), None)
        reset_token = re.search(r"token=([\w-]+)", msg.body).group(1) if msg else ""
        run.secrets.add(reset_token)
        new_pw = "Zz-Reset-Pass-4482"
        run.secrets.add(new_pw)
        ck("reset token works once", run.call(Client(), "post", "auth/reset/", {"token": reset_token, "password": new_pw})[0] == 200
           and run.call(Client(), "post", "auth/reset/", {"token": reset_token, "password": new_pw})[0] == 400)
        ck("new password works and old one does not", run.call(Client(), "post", "auth/login/", {"email": TAG + "fin@example.com", "password": new_pw})[0] == 200
           and run.call(Client(), "post", "auth/login/", {"email": TAG + "fin@example.com", "password": PW})[0] == 401)
        ck("old session dies after a reset", run.call(fin_m, "get", "auth/me/")[0] in (401,))

        # rate limit
        cache.clear()
        codes = [run.call(Client(), "post", "auth/login/", {"email": TAG + "limit@example.com", "password": "bad-password-9"})[0] for _ in range(7)]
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
        others = Workspace.objects.exclude(name="DocuTrust").count()
        run.check("only permanent data remains", others == 0, f"{others} other workspaces")

    def report(self, run):
        width = max(len(n) for n, _, _ in run.rows)
        self.stdout.write("")
        for name, ok, note in run.rows:
            self.stdout.write(f"{'PASS' if ok else 'FAIL'}  {name.ljust(width)}  {note}".rstrip())
        failed = [r for r in run.rows if not r[1]]
        self.stdout.write(f"\n{len(run.rows) - len(failed)} passed, {len(failed)} failed")
