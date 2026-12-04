"""Sign-up, sessions, invites and member administration."""

import hashlib
import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import check_password, make_password
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.core import validators
from django.db import IntegrityError, transaction
from django.http import JsonResponse
from django.utils import timezone

from . import access, authn, identity
from .audit import append_audit
from .models import Department, Invite, Membership, PasswordResetToken, Workspace, WorkspaceRole
from .policies import Actor
from .provisioning import create_workspace, ensure_system_roles, purge_workspace, unique_username
from .views import ApiError, api, body, fetch, text_field

User = get_user_model()
_DUMMY = make_password("not-a-real-password")
GENERIC_LOGIN = "Username or password is incorrect."


def clean_handle(payload, key="username"):
    try:
        return identity.clean_handle(payload.get(key))
    except ValueError as exc:
        raise ApiError(str(exc)) from None


def clean_login_name(payload):
    """The full sign-in name someone typed, as stored."""
    name = identity.normalize_login(payload.get("username"))
    if not name:
        raise ApiError("Enter your username.")
    return name


def clean_password(payload, key="password", user=None):
    password = payload.get(key)
    if not isinstance(password, str) or len(password) > 200:
        raise ApiError("Enter a password.")
    try:
        validate_password(password, user)
    except ValidationError as exc:
        raise ApiError(" ".join(exc.messages)) from None
    return password


def session_response(user, status=200, extra=None):
    response = JsonResponse({**session_json(user), **(extra or {})}, status=status)
    return authn.set_cookies(response, user, authn.issue_refresh(user))


def session_json(user):
    m = user.membership
    return {
        "user": {
            "id": m.pk, "email": user.email, "login": user.username, "display_name": m.display_name, "username": m.username,
            "role": {"code": m.role.code, "name": m.role.name, "rank": m.role.rank, "permissions": m.role.permissions or []},
            "department": {"id": m.department_id, "name": m.department.name} if m.department else None,
            "must_change_password": user.must_change_password,
        },
        "workspace": {"id": m.workspace_id, "name": m.workspace.name, "protected": m.workspace.is_protected, "kind": m.workspace.kind, "domain": identity.domain(m.workspace)},
    }


def site_url():
    return getattr(settings, "SITE_URL", "http://127.0.0.1:3100").rstrip("/")


def invite_json(inv):
    return {
        "id": inv.pk, "username": inv.email, "role": {"code": inv.role.code, "name": inv.role.name},
        "department": {"id": inv.department_id, "name": inv.department.name} if inv.department else None,
        "state": inv.state, "expires_at": inv.expires_at.isoformat(), "created_at": inv.created_at.isoformat(),
        "created_by": inv.created_by.display_name if inv.created_by else "",
    }


def _audit_fail(user, kind, email):
    m = getattr(user, "membership", None) if user else None
    digest = hashlib.sha256(email.encode()).hexdigest()[:12]
    append_audit(Actor(m) if m else None, kind, "auth", "", {"email_hash": digest}, workspace_id=m.workspace_id if m else None)


def clean_website(value):
    """Optional company website. A bare domain gets https://; anything that is not a plain web address is refused."""
    if value in (None, ""):
        return ""
    if not isinstance(value, str):
        raise ApiError("Company website must be text.")
    value = value.strip()
    if not value:
        return ""
    if "://" not in value:
        value = "https://" + value
    if len(value) > 200:
        raise ApiError("Company website is too long.")
    try:
        validators.URLValidator(schemes=["http", "https"])(value)
    except ValidationError:
        raise ApiError("Enter a valid company website, such as example.com.")
    return value


def clean_size(value):
    """Optional head count, a whole number of people."""
    if value in (None, ""):
        return None
    try:
        size = int(str(value).strip())
    except ValueError:
        raise ApiError("Number of users must be a whole number.")
    if not 1 <= size <= 1_000_000:
        raise ApiError("Number of users must be between 1 and 1,000,000.")
    return size


def free_slug(workspace_name):
    """A company address from the organization's name: acme, then acme-2, acme-3 if taken."""
    base = identity.slug_from_name(workspace_name)
    if len(base) < 3:
        base = (base + "-co")[:30] if base else "company"
    for n in range(1, 200):
        slug = base if n == 1 else f"{base[:27]}-{n}"
        try:
            slug = identity.clean_slug(slug)
        except ValueError:
            continue
        if not Workspace.objects.filter(slug=slug).exists():
            return slug
    raise ApiError("Could not make a company address from that name. Type one yourself.", 409)


def free_handle(handle, slug):
    """A username that is free in this company, offered when the one asked for is taken."""
    for n in range(2, 100):
        candidate = f"{handle[:26]}{n}"
        if not User.objects.filter(username__iexact=identity.build(candidate, slug)).exists():
            return candidate
    return handle + "1"


@api("POST", public=True)
def signup(request, actor):
    payload = body(request)
    handle = clean_handle(payload)
    name = text_field(payload, "display_name", "Your name", max_length=120)
    kind = payload.get("account_type", "solo")
    if kind not in ("solo", "organization"):
        raise ApiError("Choose solo or organization.")
    website, expected_size, designation, slug = "", None, "", None
    if kind == "organization":
        workspace_name = text_field(payload, "workspace_name", "Organization name", max_length=120)
        designation = text_field(payload, "designation", "Your role", max_length=120, required=False)
        website = clean_website(payload.get("website"))
        expected_size = clean_size(payload.get("expected_size"))
        typed = str(payload.get("company_slug") or "").strip()
        try:
            # A typed company address must be free. Left empty, one is made from the name and numbered if taken.
            slug = identity.clean_slug(typed) if typed else free_slug(workspace_name)
        except ValueError as exc:
            raise ApiError(str(exc)) from None
    else:
        workspace_name = text_field(payload, "workspace_name", "Workspace name", max_length=120, required=False) or f"{name}'s workspace"
    password = clean_password(payload)
    if authn.throttled("signup", authn.client_ip(request)):
        raise ApiError("Too many attempts. Try again later.", 429)
    login_name = identity.build(handle, slug or identity.SOLO)
    if slug and Workspace.objects.filter(slug=slug).exists():
        authn.record_failure("signup", authn.client_ip(request))
        raise ApiError("That company address is already taken. Choose another.", 409)
    if User.objects.filter(username__iexact=login_name).exists():
        authn.record_failure("signup", authn.client_ip(request))
        raise ApiError(f"That username is already taken. Try {free_handle(handle, slug or identity.SOLO)}.", 409)
    try:
        with transaction.atomic():
            user = User.objects.create_user(username=login_name, email=login_name, password=password)
            workspace, owner = create_workspace(workspace_name, user, name, kind=kind, website=website, expected_size=expected_size, designation=designation, slug=slug, handle=handle)
            append_audit(Actor(owner), "auth.signup", "user", owner.pk, {"username": login_name, "kind": kind})
    except IntegrityError:
        raise ApiError("That username or company address was just taken. Choose another.", 409) from None
    user = User.objects.select_related("membership__role", "membership__workspace", "membership__department").get(pk=user.pk)
    return session_response(user, 201)


@api("POST", public=True)
def login(request, actor):
    payload = body(request)
    email = identity.normalize_login(payload.get("username"))
    password = payload.get("password")
    ip = authn.client_ip(request)
    if authn.throttled(email, ip):
        raise ApiError("Too many attempts. Try again in a few minutes.", 429)
    user = User.objects.select_related("membership__role", "membership__workspace", "membership__department").filter(username__iexact=email).first()
    ok = isinstance(password, str) and check_password(password, user.password if user else _DUMMY)
    member = getattr(user, "membership", None) if user else None
    if ok and user and user.is_active and member and member.status == Membership.Status.FROZEN:
        # The password was right, so saying why does not help anyone guess accounts
        raise ApiError("Your account is frozen after three strikes for absences. Ask an administrator to restore it.", 403)
    if not (ok and user and user.is_active and member and member.status == Membership.Status.ACTIVE):
        authn.record_failure(email, ip)
        _audit_fail(user, "auth.login.fail", email)
        raise ApiError(GENERIC_LOGIN, 401)
    authn.clear_failures(email, ip)
    append_audit(Actor(member), "auth.login", "user", member.pk, {})
    return session_response(user)


@api("POST", public=True)
def logout(request, actor):
    raw = request.COOKIES.get(authn.REFRESH_COOKIE)
    if raw:
        row = authn.RefreshToken.objects.filter(token_hash=authn.hash_token(raw)).first()
        if row:
            authn.RefreshToken.objects.filter(family=row.family, revoked_at=None).update(revoked_at=timezone.now())
    return authn.clear_cookies(JsonResponse({"ok": True}))


@api("POST", public=True)
def refresh(request, actor):
    raw = request.COOKIES.get(authn.REFRESH_COOKIE)
    rotated = authn.rotate_refresh(raw) if raw else None
    if rotated:
        user = User.objects.select_related("membership__role", "membership__workspace", "membership__department").get(pk=rotated[0].pk)
        member = getattr(user, "membership", None)
        if member is None or member.status != Membership.Status.ACTIVE:
            rotated = None
    if not rotated:
        return authn.clear_cookies(JsonResponse({"error": "Sign in to continue."}, status=401))
    response = JsonResponse(session_json(user))
    return authn.set_cookies(response, user, rotated[1])


@api("GET")
def me(request, actor):
    return session_json(actor.persona.user)


@api("POST")
def change_password(request, actor):
    payload = body(request)
    user = actor.persona.user
    if not isinstance(payload.get("current"), str) or not user.check_password(payload["current"]):
        raise ApiError("Your current password is incorrect.", 403)
    user.set_password(clean_password(payload, "password", user))
    user.must_change_password = False
    user.save(update_fields=["password", "must_change_password"])
    authn.revoke_user_sessions(user)
    append_audit(actor, "auth.password.change", "user", actor.persona.pk, {})
    return session_response(user)


@api("POST", public=True)
def forgot(request, actor):
    email = clean_login_name(body(request))
    ip = authn.client_ip(request)
    if authn.throttled("forgot", ip):
        raise ApiError("Too many attempts. Try again later.", 429)
    authn.record_failure("forgot", ip)
    user = User.objects.filter(username__iexact=email, is_active=True).first()
    member = getattr(user, "membership", None) if user else None
    if member and member.status == Membership.Status.ACTIVE:
        raw = authn.create_reset_token(user)
        send_mail(
            "Reset your DocuTrust password",
            f"Open this link within one hour to choose a new password:\n{site_url()}/reset-password?token={raw}\n"
            "If you did not ask for this, ignore this message.",
            None, [email], fail_silently=True,
        )
        append_audit(Actor(member), "auth.password.reset_requested", "user", member.pk, {})
    return {"ok": True}


@api("POST", public=True)
def reset(request, actor):
    payload = body(request)
    ip = authn.client_ip(request)
    if authn.throttled("reset", ip):
        raise ApiError("Too many attempts. Try again later.", 429)
    raw = payload.get("token")
    row = PasswordResetToken.objects.select_related("user").filter(token_hash=authn.hash_token(raw if isinstance(raw, str) else "")).first()
    if not row or row.used_at or row.expires_at <= timezone.now() or not row.user.is_active:
        authn.record_failure("reset", ip)
        raise ApiError("This reset link is not valid or has expired.", 400)
    user = row.user
    user.set_password(clean_password(payload, "password", user))
    user.must_change_password = False
    user.save(update_fields=["password", "must_change_password"])
    row.used_at = timezone.now()
    row.save(update_fields=["used_at"])
    authn.revoke_user_sessions(user)
    member = getattr(user, "membership", None)
    if member:
        append_audit(Actor(member), "auth.password.reset", "user", member.pk, {})
    return {"ok": True}


# ------------------------------------------------------------------ invites

@api("GET", "POST", org=True)
def invites(request, actor):
    if not (actor.can("users.invite") or actor.can("users.invite_scoped")):
        raise ApiError("You are not allowed to invite people.", 403)
    if request.method == "GET":
        rows = Invite.objects.filter(workspace_id=actor.workspace_id).select_related("role", "department", "created_by")
        if not actor.can("users.invite"):
            rows = rows.filter(created_by=actor.persona)
        return {"invites": [invite_json(i) for i in rows[:200]]}
    from . import abuse, usage

    abuse.limit(actor, "invite")
    try:
        usage.check_members(actor.persona.workspace)
    except usage.LimitReached as exc:
        raise ApiError(str(exc), 403) from None
    payload = body(request)
    email = identity.build(clean_handle(payload), actor.persona.workspace)
    role = WorkspaceRole.objects.filter(workspace_id=actor.workspace_id, code=payload.get("role")).first()
    if role is None or not access.can_assign_role(actor, role):
        raise ApiError("You cannot invite someone into that role.", 403)
    department = access.workspace_department(actor, payload.get("department_id"))
    if department is False:
        raise ApiError("Department not found.", 404)
    if not access.can_invite_into(actor, department):
        raise ApiError("You can only invite into departments you manage.", 403)
    if User.objects.filter(username__iexact=email).exists():
        raise ApiError("That username is already taken. Choose another.", 409)
    raw = authn.new_token()
    with transaction.atomic():
        Invite.objects.filter(workspace_id=actor.workspace_id, email__iexact=email, used_at=None, revoked_at=None).update(revoked_at=timezone.now())
        invite = Invite.objects.create(
            workspace_id=actor.workspace_id, email=email, role=role, department=department,
            token_hash=authn.hash_token(raw), created_by=actor.persona,
            expires_at=timezone.now() + timedelta(seconds=authn.INVITE_TTL),
        )
        append_audit(actor, "invite.create", "invite", invite.pk, {"email": email, "role": role.code})
    url = f"{site_url()}/accept-invite?token={raw}"
    send_mail(
        f"You are invited to {actor.persona.workspace.name} on DocuTrust",
        f"Open this link within 72 hours to join as {role.name}:\n{url}", None, [email], fail_silently=True,
    )
    return {"invite": invite_json(invite), "invite_url": url}, 201


@api("POST", org=True)
def invite_revoke(request, actor, invite_id):
    invite = fetch(Invite, invite_id, "Invite", Invite.objects.filter(workspace_id=actor.workspace_id).select_related("role", "department", "created_by"))
    if not (actor.can("users.invite") or (actor.can("users.invite_scoped") and invite.created_by_id == actor.persona.pk)):
        raise ApiError("You are not allowed to revoke this invite.", 403)
    if invite.state == "pending":
        invite.revoked_at = timezone.now()
        invite.save(update_fields=["revoked_at"])
        append_audit(actor, "invite.revoke", "invite", invite.pk, {"email": invite.email})
    return {"invite": invite_json(invite)}


@api("POST", public=True)
def accept_invite(request, actor):
    payload = body(request)
    ip = authn.client_ip(request)
    if authn.throttled("invite", ip):
        raise ApiError("Too many attempts. Try again later.", 429)
    raw = payload.get("token")
    invite = Invite.objects.select_related("role", "department", "workspace").filter(
        token_hash=authn.hash_token(raw if isinstance(raw, str) else "")).first()
    if not invite or invite.state != "pending" or User.objects.filter(username__iexact=invite.email).exists():
        authn.record_failure("invite", ip)
        raise ApiError("This invitation is not valid or has expired.", 400)
    name = text_field(payload, "display_name", "Your name", max_length=120)
    password = clean_password(payload)
    with transaction.atomic():
        user = User.objects.create_user(username=invite.email, email=invite.email, password=password)
        member = Membership.objects.create(
            workspace=invite.workspace, user=user, role=invite.role, department=invite.department,
            display_name=name, email=invite.email, username=unique_username(invite.workspace, invite.email.split("@")[0]),
            reports_to=invite.created_by if invite.created_by and invite.created_by.role.rank > invite.role.rank else None,
        )
        invite.used_at = timezone.now()
        invite.save(update_fields=["used_at"])
        append_audit(Actor(member), "invite.accept", "invite", invite.pk, {"role": invite.role.code})
    user = User.objects.select_related("membership__role", "membership__workspace", "membership__department").get(pk=user.pk)
    return session_response(user, 201)


# ------------------------------------------------------------------ members

def create_member(request, actor):
    """Owner or Admin creates an account with a temporary password the person must change."""
    if not actor.can("users.manage"):
        raise ApiError("You are not allowed to create accounts.", 403)
    payload = body(request)
    handle = clean_handle(payload)
    email = identity.build(handle, actor.persona.workspace)
    name = text_field(payload, "display_name", "Name", max_length=120)
    role = WorkspaceRole.objects.filter(workspace_id=actor.workspace_id, code=payload.get("role")).first()
    if role is None or not access.can_assign_role(actor, role):
        raise ApiError("You cannot create someone in that role.", 403)
    department = access.workspace_department(actor, payload.get("department_id"))
    if department is False:
        raise ApiError("Department not found.", 404)
    if User.objects.filter(username__iexact=email).exists():
        raise ApiError("That username is already taken. Choose another.", 409)
    temp = payload.get("temp_password") if isinstance(payload.get("temp_password"), str) else secrets.token_urlsafe(9)
    try:
        validate_password(temp)
    except ValidationError as exc:
        raise ApiError(" ".join(exc.messages)) from None
    with transaction.atomic():
        user = User.objects.create_user(username=email, email=email, password=temp)
        user.must_change_password = True
        user.save(update_fields=["must_change_password"])
        member = Membership.objects.create(
            workspace_id=actor.workspace_id, user=user, role=role, department=department, display_name=name,
            email=email, username=unique_username(actor.persona.workspace, handle),
        )
        append_audit(actor, "member.create", "member", member.pk, {"email": email, "role": role.code})
    return member, temp


def set_status(actor, member_id, status, reason=""):
    member = fetch(Membership, member_id, "Member", Membership.objects.filter(workspace_id=actor.workspace_id).select_related("role", "department"))
    if not access.can_manage_member(actor, member):
        raise ApiError("You cannot change this member.", 403)
    was_frozen = member.status == Membership.Status.FROZEN
    member.status = status
    if status == Membership.Status.ACTIVE and was_frozen:
        member.strikes = 0
    member.save(update_fields=["status", "strikes"])
    if status == Membership.Status.DEACTIVATED:
        authn.revoke_user_sessions(member.user)
    append_audit(actor, f"member.{'deactivate' if status == 'deactivated' else 'reactivate'}", "member", member.pk, {"email": member.email, "restored_from_freeze": was_frozen, **({"reason": reason} if reason else {})})
    return member


@api("POST", org=True)
def member_deactivate(request, actor, member_id):
    """Pause someone's access. An optional reason (up to 200 characters) is written to the audit log."""
    payload = body(request) if request.body and request.content_type == "application/json" else {}
    reason = payload.get("reason", "")
    if not isinstance(reason, str) or len(reason.strip()) > 200:
        raise ApiError("The reason must be text of up to 200 characters.")
    return {"ok": True, "status": set_status(actor, member_id, Membership.Status.DEACTIVATED, reason.strip()).status}


@api("POST", org=True)
def member_reactivate(request, actor, member_id):
    return {"ok": True, "status": set_status(actor, member_id, Membership.Status.ACTIVE).status}


def settings_json(workspace, actor):
    return {
        "name": workspace.name, "kind": workspace.kind, "website": workspace.website,
        "expected_size": workspace.expected_size, "created_at": workspace.created_at.isoformat(),
        "is_protected": workspace.is_protected, "can_manage": actor.can("workspace.manage"), "company_code": workspace.company_code,
    }


@api("GET", "PATCH", "DELETE")
def workspace_settings(request, actor):
    """The workspace's own details. Everyone reads them; only the Owner edits or deletes."""
    workspace = actor.persona.workspace
    if request.method == "GET":
        return settings_json(workspace, actor)
    if not actor.can("workspace.manage"):
        raise ApiError("Only the Owner can change or delete the workspace.", 403)
    payload = body(request)
    if request.method == "PATCH":
        if "name" in payload:
            workspace.name = text_field(payload, "name", "Workspace name", max_length=120)
        if "website" in payload:
            workspace.website = clean_website(payload["website"])
        if "expected_size" in payload:
            workspace.expected_size = clean_size(payload["expected_size"])
        workspace.save()
        append_audit(actor, "workspace.update", "workspace", workspace.pk, {"name": workspace.name})
        return settings_json(workspace, actor)
    # DELETE: the Owner types the workspace name and their password, then everything is removed
    user = actor.persona.user
    if workspace.is_protected:
        raise ApiError("This workspace is protected and cannot be deleted.", 403)
    if payload.get("confirm_name") != workspace.name:
        raise ApiError("Type the workspace name exactly to confirm.")
    if not isinstance(payload.get("password"), str) or not user.check_password(payload["password"]):
        raise ApiError("Your password is incorrect.", 403)
    purge_workspace(workspace)
    return authn.clear_cookies(JsonResponse({"deleted": True}))
