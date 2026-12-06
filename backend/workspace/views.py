"""JSON API. Every handler resolves the signed-in member first; every query starts from their workspace."""

import csv
import datetime
import io
import json
import logging
import re
import time
from contextvars import ContextVar
from datetime import timedelta
from functools import wraps

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models.deletion import ProtectedError
from django.db.models import Q
from django.http import FileResponse, Http404, HttpResponse, JsonResponse, StreamingHttpResponse
from django.utils import timezone
from django.utils.text import slugify
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from . import access, authn
from .hierarchy import can_view_member, subordinate_ids
from . import extras, forms, identity, meetings, moderation, providers, roomai, router, services, shares, usage
from .audit import ORIGIN, append_audit, describe_device, people_summary, verify_chain
from . import abuse
from .models import (
    AIMessage,
    AIThread,
    Announcement,
    AuditEvent,
    RoomRead,
    RoomTyping,
    DocumentShare,
    Membership,
    Department,
    Note,
    TeamMessage,
    TeamRoom,
    WorkspaceDocument,
    WorkspaceRole,
)
from .policies import (
    AccessScope,
    Unauthenticated,
    accessible_documents,
    can_assign_permissions,
    document_queryset,
    resolve_actor,
)
from .retrieval import ALLOWED_EXTENSIONS, signature_note
from .permissions import PERMISSIONS as PERMISSION_ROWS, ROLE_DEFS

MAX_JSON_BODY = 128 * 1024
CURRENT_WS = ContextVar("current_workspace", default=None)


def ws(model):
    """Rows of ``model`` in the caller's workspace. The first filter on every workspace query."""
    return model.objects.filter(workspace_id=CURRENT_WS.get())


class ApiError(Exception):
    def __init__(self, message, status=400, **extra):
        super().__init__(message)
        self.message, self.status, self.extra = message, status, extra


def api(*methods, perm=None, public=False, org=False, org_write=False):
    """Resolve the signed-in member, enforce an optional permission, and map errors to JSON."""

    def decorator(view):
        @csrf_exempt
        @require_http_methods(list(methods))
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            ORIGIN.set((authn.client_ip(request), describe_device(request.META.get("HTTP_USER_AGENT", ""))))
            try:
                actor = None
                if not public:
                    try:
                        actor = resolve_actor(request)
                    except Unauthenticated as exc:
                        raise ApiError(str(exc), 401) from None
                    CURRENT_WS.set(actor.workspace_id)
                    if actor.persona.user.must_change_password and view.__name__ not in ("me", "change_password"):
                        raise ApiError("Change your temporary password first.", 403, must_change_password=True)
                if perm and not actor.can(perm):
                    raise ApiError("You do not have permission to do that.", 403)
                if (org or (org_write and request.method != "GET")) and actor.persona.workspace.kind == "solo":
                    raise ApiError("This is only available to organization accounts.", 404)
                result = view(request, actor, *args, **kwargs)
            except ApiError as exc:
                return JsonResponse({"error": exc.message, **exc.extra}, status=exc.status)
            except abuse.Blocked as exc:
                response = JsonResponse({"error": exc.message, "kind": exc.kind, "retry_after": exc.retry_after}, status=429)
                response["Retry-After"] = str(exc.retry_after)
                return response
            if isinstance(result, tuple):
                return JsonResponse(result[0], status=result[1])
            if isinstance(result, dict):
                return JsonResponse(result)
            return result

        return wrapper

    return decorator


def body(request):
    if request.content_type != "application/json":
        raise ApiError("Send a JSON request body.")
    if len(request.body) > MAX_JSON_BODY:
        raise ApiError("Request body is too large.", 413)
    try:
        payload = json.loads(request.body or b"{}")
    except (json.JSONDecodeError, UnicodeDecodeError):
        raise ApiError("Invalid JSON request body.") from None
    if not isinstance(payload, dict):
        raise ApiError("The JSON body must be an object.")
    return payload


def text_field(payload, key, label, *, max_length, required=True, default=""):
    value = payload.get(key, default)
    if value is None:
        value = default
    if not isinstance(value, str):
        raise ApiError(f"{label} must be text.")
    value = value.strip()
    if required and not value:
        raise ApiError(f"{label} is required.")
    if len(value) > max_length:
        raise ApiError(f"{label} must be at most {max_length} characters.")
    return value


def fetch(model, pk, label="Item", queryset=None):
    if queryset is None:
        queryset = ws(model) if any(f.name == "workspace" for f in model._meta.fields) else model.objects
    try:
        return queryset.get(pk=int(pk))
    except (model.DoesNotExist, TypeError, ValueError):
        raise ApiError(f"{label} not found.", 404) from None


def department_or_none(value):
    if value in (None, "", "null"):
        return None
    return fetch(Department, value, "Department")


def ids_list(value, label):
    if not isinstance(value, list) or len(value) > 300 or not all(isinstance(i, int) and not isinstance(i, bool) for i in value):
        raise ApiError(f"{label} must be a list of ids.")
    return list(dict.fromkeys(value))


# ------------------------------------------------------------------ serializers

def department_json(dept):
    return {"id": dept.pk, "name": dept.name, "parent_id": dept.parent_id, "description": dept.description}


def role_json(role):
    return {
        "id": role.pk, "code": role.code, "name": role.name, "description": role.description,
        "permissions": role.permissions or [], "is_system": role.is_system, "rank": role.rank,
    }


def member_json(member):
    return {
        "id": member.pk,
        "username": member.username,
        "display_name": member.display_name,
        "role": {"id": member.role.pk, "code": member.role.code, "name": member.role.name},
        "department": department_json(member.department) if member.department else None,
        "reports_to_id": member.reports_to_id,
        "managed_department_ids": [d.pk for d in member.managed_departments.all()],
        "is_active": member.is_active,
        "status": member.status,
        "email": member.email,
        "is_protected": member.role.code == "owner",
    }


def members_queryset():
    return ws(Membership).select_related("role", "department").prefetch_related("managed_departments")


def access_summary(doc):
    if doc.access_mode == WorkspaceDocument.AccessMode.SCOPE:
        parts = [r.name for r in doc.role_grants.all()] + [d.name for d in doc.department_grants.all()] + [
            p.display_name for p in doc.persona_grants.all()
        ]
        return "Admin-defined: " + ", ".join(parts) if parts else "Only the owner"
    return f"{doc.department.name} department" if doc.department_id else "Company-wide"


def document_json(doc, actor):
    editable = actor.can("documents.manage") or doc.owner_id == actor.persona.pk
    data = {
        "id": doc.pk,
        "title": doc.title,
        "filename": doc.original_filename,
        "mime_type": doc.mime_type,
        "size_bytes": doc.size_bytes,
        "sha256": doc.sha256,
        "owner": doc.owner_label,
        "department": department_json(doc.department) if doc.department else None,
        "access_mode": doc.access_mode,
        "access_summary": access_summary(doc),
        "chunk_count": doc.chunk_count,
        "version": doc.version_number,
        "created_at": doc.created_at.isoformat(),
        "indexed_at": doc.indexed_at.isoformat() if doc.indexed_at else None,
        "index_note": signature_note(doc.index_signature),
        "can_edit": editable,
        "can_delete": editable,
    }
    if editable:
        data["grants"] = {
            "roles": [r.pk for r in doc.role_grants.all()],
            "departments": [d.pk for d in doc.department_grants.all()],
            "personas": [p.pk for p in doc.persona_grants.all()],
        }
    return data


def unread_info(room, actor):
    """New messages from other people since this person last had the room open, and how many of them @mention them.
    A new member starts from when they joined."""
    read = RoomRead.objects.filter(room=room, member=actor.persona).first()
    rows = room.messages.filter(deleted_at=None).exclude(sender=actor.persona)
    rows = rows.filter(pk__gt=read.last_read_id) if read else rows.filter(created_at__gt=actor.persona.user.date_joined)
    pattern = re.compile(rf"(?<![\w@.])@{re.escape(actor.persona.username)}(?![\w-]|\.\w)", re.I)
    texts = list(rows.values_list("content", flat=True)[:300])
    return len(texts), sum(1 for t in texts if pattern.search(t))


def mark_room_read(room, actor):
    latest = room.messages.order_by("-id").values_list("id", flat=True).first() or 0
    row, _ = RoomRead.objects.get_or_create(room=room, member=actor.persona, defaults={"last_read_id": latest})
    if row.last_read_id < latest:
        row.last_read_id = latest
        row.save(update_fields=["last_read_id"])


def room_json(room, actor):
    return {
        "id": room.pk,
        "name": room.name,
        "description": room.description,
        "scope": room.scope,
        "department": department_json(room.department) if room.department else None,
        "is_general": room.is_general,
        "meeting_assistant": room.meeting_assistant,
        "member_ids": [m.pk for m in room.members.all()],
        "created_by": room.created_by.display_name if room.created_by else "",
        "can_manage": not room.is_general and (actor.can("rooms.view_all") or room.created_by_id == actor.persona.pk),
        "unread": (info := unread_info(room, actor))[0],
        "mentions": info[1],
    }


ASSISTANT_LABELS = {"Assistant", "Meeting assistant"}
ADMIN_RANK = ROLE_DEFS["admin"][1]


def sender_role(message):
    """The badge shown beside a sender: their role, or "AI" for the assistant. None for someone who has left."""
    if message.sender_id is not None:
        role = message.sender.role
        return {"code": role.code, "name": role.name, "rank": role.rank}
    if message.sender_label in ASSISTANT_LABELS:
        return {"code": "assistant", "name": "AI", "rank": -1}
    return None


MANAGER_RANK = ROLE_DEFS["manager"][1]


def can_edit_message(actor, message):
    """Only the author edits a message, and not once it is deleted. Nobody edits anyone else's, whatever their role."""
    return message.deleted_at is None and message.sender_id is not None and message.sender_id == actor.persona.pk


def can_delete_message(actor, message):
    """Authors delete their own. A Manager or higher deletes what someone of a lower role (or the assistant) wrote."""
    if message.deleted_at is not None:
        return False
    if message.sender_id is not None and message.sender_id == actor.persona.pk:
        return True
    mine = actor.role.rank
    if mine < MANAGER_RANK:
        return False
    return message.sender_id is None or message.sender.role.rank < mine


def room_message_json(message, actor=None):
    return {
        "id": message.pk,
        "sender": message.sender_label,
        "sender_id": message.sender_id,
        "role": sender_role(message),
        "content": "" if message.deleted_at else message.content,
        "created_at": message.created_at.isoformat(),
        "edited_at": message.edited_at.isoformat() if message.edited_at else None,
        "edited_by": message.edited_by_label or None,
        "deleted": message.deleted_at is not None,
        "deleted_by": message.deleted_by_label or None,
        "can_edit": can_edit_message(actor, message) if actor else False,
        "can_delete": can_delete_message(actor, message) if actor else False,
    }


def audit_json(event):
    return {
        "sequence": event.sequence,
        "timestamp": event.timestamp.isoformat(),
        "actor_id": event.actor_id,
        "actor": event.actor_label,
        "role": event.actor_role,
        "department": event.actor_department,
        "event_type": event.event_type,
        "object_type": event.object_type,
        "object_id": event.object_id,
        "details": event.details,
        "previous_hash": event.previous_hash,
        "event_hash": event.event_hash,
    }


AUTO_NOTES = {
    "private": "Auto picks the model for each job. Questions about your documents always run on the workspace server.",
    "cloud": "Beta: Auto uses Gemini for everything, including questions about your documents. A local model is used only if it is installed.",
}


def auto_entry():
    return {
        "id": router.AUTO,
        "label": "Auto",
        "kind": "auto",
        "external": False,
        "status": "ready",
        "available": True,
        "note": AUTO_NOTES[providers.ai_mode()],
        "models": [],
        "default_model": "",
    }


def workspace_catalog(workspace):
    """What people can pick in the chat: Auto (preselected unless an admin picked a default) and the local models the
    company runs. Cloud models are reached through Auto and the router. In the cloud beta a local model is listed only
    when it is installed and reachable."""
    mode = providers.ai_mode()
    catalog = providers.provider_catalog()
    local = [p for p in catalog["providers"] if p["kind"] == "local" and (mode == "private" or p["available"])]
    catalog["providers"] = [auto_entry(), *local]
    catalog["selected"] = {"provider": router.AUTO, "model": ""}
    chosen = next((p for p in catalog["providers"] if p["id"] == workspace.ai_provider and p["available"]), None)
    if chosen:
        model = workspace.ai_model if workspace.ai_model in chosen["models"] else chosen["default_model"]
        catalog["selected"] = {"provider": chosen["id"], "model": model}
    catalog["allow_cloud"] = workspace.allow_cloud
    catalog["mode"] = mode
    return catalog


def capabilities(actor):
    return {
        "upload_scope": actor.can("documents.manage"),
        "create_rooms": actor.can("rooms.create"),
        "manage_departments": actor.can("departments.manage"),
        "manage_members": actor.can("users.manage") or actor.can("users.manage_scoped"),
        "invite_members": actor.can("users.invite") or actor.can("users.invite_scoped"),
        "manage_roles": actor.can("roles.edit"),
        "view_audit": actor.can("audit.view"),
        "view_usage": actor.can("usage.view"),
        "manage_workspace": actor.can("workspace.manage"),
        "manage_ai": actor.can("ai.settings"),
        "manage_announcements": actor.can("announcements.manage"),
    }


# ------------------------------------------------------------------ bootstrap

@api("GET")
def bootstrap(request, actor):
    return {
        "user": {
            "id": actor.persona.pk,
            "username": actor.persona.username,
            "display_name": actor.label,
            "role": {"code": actor.role.code, "name": actor.role.name, "permissions": actor.role.permissions or []},
            "department": department_json(actor.department) if actor.department else None,
        },
        "capabilities": capabilities(actor),
        "personas": [member_json(m) for m in members_queryset().filter(status="active")],
        "departments": [department_json(d) for d in ws(Department).all()],
        "roles": [role_json(r) for r in ws(WorkspaceRole).all()],
        "permission_catalog": [{"key": k, "label": label, "description": desc} for k, label, desc in PERMISSION_ROWS],
        "models": workspace_catalog(actor.persona.workspace),
        "limits": {
            "max_upload_bytes": services.max_upload_bytes(),
            "extensions": sorted(ALLOWED_EXTENSIONS),
        },
        "workspace": {"id": actor.workspace_id, "name": actor.persona.workspace.name, "code": actor.persona.workspace.company_code, "kind": actor.persona.workspace.kind, "domain": identity.domain(actor.persona.workspace)},
    }


def _reindex_error(exc):
    return str(exc) or "The file could not be read."


@api("POST")
def document_reindex(request, actor, document_id):
    document = visible_document(actor, document_id)
    if not (actor.can("documents.manage") or document.owner_id == actor.persona.pk):
        raise ApiError("Only the owner or an administrator can re-index this document.", 403)
    try:
        count = services.reindex_document(actor, document)
    except ValueError as exc:
        raise ApiError(_reindex_error(exc)) from None
    document = fetch(WorkspaceDocument, document.pk, queryset=document_queryset(actor))
    return {"document": document_json(document, actor), "chunks": count}


@api("POST", perm="documents.manage")
def documents_reindex(request, actor):
    """Rebuild every document in the workspace whose index is out of date; {"all": true} rebuilds them all."""
    force = bool(body(request).get("all")) if request.body else False
    done, failed = 0, []
    for document in ws(WorkspaceDocument).order_by("id"):
        if not force and not signature_note(document.index_signature):
            continue
        try:
            services.reindex_document(actor, document)
            done += 1
        except ValueError as exc:
            failed.append({"id": document.pk, "title": document.title, "error": _reindex_error(exc)})
    return {"reindexed": done, "failed": failed}


def ai_settings_json(workspace):
    since = timezone.now() - timedelta(days=30)
    return {
        "provider": workspace.ai_provider,
        "model": workspace.ai_model,
        "allow_cloud": workspace.allow_cloud,
        "mode": providers.ai_mode(),
        "priority": workspace.ai_priority or router.DEFAULT_PRIORITY,
        "priorities": [{"id": key, "label": label} for key, label in router.PRIORITIES.items()],
        "cloud_tasks": list(workspace.cloud_tasks or []),
        "policy": router.policy(workspace),
        "cloud_sends_30d": ws(AuditEvent).filter(event_type="ai.cloud_send", timestamp__gte=since).count(),
        "catalog": providers.provider_catalog(),
    }


@api("GET", "PATCH", perm="ai.settings")
def ai_settings(request, actor):
    workspace = actor.persona.workspace
    if request.method == "PATCH":
        payload = body(request)
        catalog = providers.provider_catalog()
        if "allow_cloud" in payload:
            if not isinstance(payload["allow_cloud"], bool):
                raise ApiError("allow_cloud must be true or false.")
            workspace.allow_cloud = payload["allow_cloud"]
        if "priority" in payload:
            if payload["priority"] not in router.PRIORITIES:
                raise ApiError("Priority must be privacy, balanced or speed.")
            workspace.ai_priority = payload["priority"]
        if "cloud_tasks" in payload:
            tasks = payload["cloud_tasks"]
            if not isinstance(tasks, list) or any(not isinstance(t, str) for t in tasks):
                raise ApiError("cloud_tasks must be a list of task names.")
            unknown = [t for t in tasks if t not in router.TASKS]
            if unknown:
                raise ApiError("Unknown task: " + unknown[0][:40] + ".")
            if any(router.TASKS[t]["data"] == "document" for t in tasks):
                raise ApiError("Questions about documents always run on the workspace server and cannot use a cloud model.")
            workspace.cloud_tasks = sorted(set(tasks))
        if "provider" in payload:
            provider = str(payload["provider"] or "")
            if provider == router.AUTO:
                provider = ""
            info = next((p for p in catalog["providers"] if p["id"] == provider), None)
            if provider and info is None:
                raise ApiError("Unsupported provider.")
            if provider and info["kind"] == "cloud" and not workspace.allow_cloud:
                raise ApiError("Turn cloud models on before choosing one as the default.")
            model = str(payload.get("model") or "")
            if provider and model and info["models"] and model not in info["models"]:
                raise ApiError("That model is not offered by this provider.")
            workspace.ai_provider, workspace.ai_model = provider, model if provider else ""
        elif workspace.ai_provider and not workspace.allow_cloud:
            current = next((p for p in catalog["providers"] if p["id"] == workspace.ai_provider), None)
            if current and current["kind"] == "cloud":
                workspace.ai_provider = workspace.ai_model = ""
        workspace.save()
        append_audit(actor, "ai.settings.update", "workspace", workspace.pk, {
            "provider": workspace.ai_provider, "model": workspace.ai_model, "allow_cloud": workspace.allow_cloud,
            "priority": workspace.ai_priority, "cloud_tasks": list(workspace.cloud_tasks or []),
        })
    return ai_settings_json(workspace)


@api("POST", perm="ai.settings")
def ai_route_preview(request, actor):
    abuse.limit(actor, "preview")
    """Where a piece of text would be sent, so an Owner can try the rules without calling any model. Nothing is stored."""
    payload = body(request)
    task = payload.get("task") or "form_draft"
    if task not in router.TASKS:
        raise ApiError("Unknown task.")
    text = str(payload.get("text") or "")[:4000]
    try:
        return router.preview(actor.persona.workspace, task, text, payload.get("provider"))
    except ValueError as exc:
        raise ApiError(str(exc)) from None


@api("GET", perm="usage.view")
def workspace_usage(request, actor):
    return usage.summary(actor.persona.workspace)


# ------------------------------------------------------------------ documents

def parse_grants(raw):
    if not raw:
        payload = {}
    else:
        try:
            payload = json.loads(raw) if isinstance(raw, str) else raw
        except json.JSONDecodeError:
            raise ApiError("grants must be valid JSON.") from None
    if not isinstance(payload, dict):
        raise ApiError("grants must be an object.")
    roles = ids_list(payload.get("roles", []), "Role grants")
    departments = ids_list(payload.get("departments", []), "Department grants")
    personas = ids_list(payload.get("personas", []), "Person grants")
    found = {
        "roles": list(ws(WorkspaceRole).filter(pk__in=roles)),
        "departments": list(ws(Department).filter(pk__in=departments)),
        "personas": list(ws(Membership).filter(pk__in=personas)),
    }
    if (len(found["roles"]), len(found["departments"]), len(found["personas"])) != (
        len(roles), len(departments), len(personas)
    ):
        raise ApiError("One or more grants refer to something that does not exist.")
    return found


def valid_mode(value):
    if value not in {v for v, _ in WorkspaceDocument.AccessMode.choices}:
        raise ApiError("access_mode must be 'rbac' or 'scope'.")
    return value


@api("GET", "POST")
def documents(request, actor):
    if request.method == "GET":
        query = request.GET.get("q", "").strip()
        if query:
            if len(query) > 300:
                raise ApiError("Search text is too long.")
            return {"query": query, "results": services.search_documents(actor, query)}
        docs = accessible_documents(actor)
        return {"documents": [document_json(d, actor) for d in docs]}

    if not (actor.can("documents.upload") or actor.can("documents.manage")):
        raise ApiError("Your role cannot upload documents.", 403)
    abuse.limit(actor, "upload")
    upload = request.FILES.get("file")
    if not upload:
        raise ApiError("Choose a file to upload.")
    mode = valid_mode(request.POST.get("access_mode") or "rbac")
    if actor.can("documents.manage"):
        raw_department = request.POST.get("department_id")
        department = actor.department if raw_department is None else department_or_none(raw_department)
        grants = parse_grants(request.POST.get("grants"))
    else:
        department = actor.department
        raw_department = request.POST.get("department_id")
        if raw_department not in (None, "") and str(raw_department) != str(actor.persona.department_id):
            raise ApiError("You can only upload to your own department.", 403)
        if request.POST.get("grants") not in (None, "", "{}"):
            raise ApiError("Only administrators can define access scopes.", 403)
        grants = {"roles": [], "departments": [], "personas": []}
        if mode == "rbac" and department is None:
            raise ApiError("You have no department, so uploads can only be kept private to you.")
    try:
        document = services.store_document(
            actor=actor, uploaded_file=upload, title=request.POST.get("title", ""),
            department=department, access_mode=mode, grants=grants,
        )
    except ValueError as exc:
        raise ApiError(str(exc)) from None
    document = fetch(WorkspaceDocument, document.pk, queryset=document_queryset(actor))
    return {"document": document_json(document, actor)}, 201


def visible_document(actor, document_id):
    document = fetch(WorkspaceDocument, document_id, "Document", document_queryset(actor))
    if not AccessScope(actor).can_access_document(document):
        raise ApiError("Document not found.", 404)
    return document


@api("GET", "PATCH", "DELETE")
def document_detail(request, actor, document_id):
    document = visible_document(actor, document_id)
    if request.method == "GET":
        append_audit(actor, "document.view", "document", document.pk, {"title": document.title})
        return {
            "document": document_json(document, actor),
            "chunks": [{"id": c.pk, "index": c.index, "page": c.page_number, "text": c.text} for c in document.chunks.all()],
        }
    manage = actor.can("documents.manage")
    if not (manage or document.owner_id == actor.persona.pk):
        raise ApiError("Only the owner or an administrator can change this document.", 403)

    if request.method == "DELETE":
        services.delete_document(actor, document)
        return {"deleted": True}

    payload = body(request)
    changes = {}
    with transaction.atomic():
        if "title" in payload:
            document.title = text_field(payload, "title", "Title", max_length=200)
        if "access_mode" in payload:
            document.access_mode = valid_mode(payload["access_mode"])
        if "department_id" in payload:
            if not manage:
                raise ApiError("Only administrators can move a document between departments.", 403)
            document.department = department_or_none(payload["department_id"])
        grants = None
        if "grants" in payload:
            if not manage:
                raise ApiError("Only administrators can define access scopes.", 403)
            grants = parse_grants(payload["grants"])
        if not manage and document.access_mode == "rbac" and document.department_id is None:
            raise ApiError("This document has no department, so it can only be kept private.")
        before = access_summary(document)
        document.save()
        if grants is not None:
            document.role_grants.set(grants["roles"])
            document.department_grants.set(grants["departments"])
            document.persona_grants.set(grants["personas"])
        document = fetch(WorkspaceDocument, document.pk, queryset=document_queryset(actor))
        after = access_summary(document)
        changes = {"title": document.title, "access_mode": document.access_mode, "access": after, "previous_access": before}
        append_audit(actor, "document.access.update", "document", document.pk, changes)
    return {"document": document_json(document, actor)}


@api("GET")
def document_file(request, actor, document_id):
    document = visible_document(actor, document_id)
    try:
        handle = document.file.open("rb")
    except OSError:
        raise Http404("Document file is unavailable.") from None
    append_audit(actor, "document.download", "document", document.pk, {"title": document.title})
    response = FileResponse(handle, as_attachment=True, filename=document.original_filename)
    response["X-Content-Type-Options"] = "nosniff"
    return response


def version_json(v, current=False):
    return {"number": v.number, "filename": v.original_filename, "size_bytes": v.size_bytes, "sha256": v.sha256,
            "uploaded_at": v.uploaded_at.isoformat(), "by": v.created_by_label, "note": v.note, "current": current}


@api("GET", "POST")
def document_versions(request, actor, document_id):
    document = visible_document(actor, document_id)
    if request.method == "GET":
        current = {"number": document.version_number, "filename": document.original_filename, "size_bytes": document.size_bytes,
                   "sha256": document.sha256, "uploaded_at": document.updated_at.isoformat(), "by": document.owner_label, "note": "", "current": True}
        return {"versions": [current, *[version_json(v) for v in document.versions.all()]]}
    if not (actor.can("documents.manage") or document.owner_id == actor.persona.pk):
        raise ApiError("Only the owner or an administrator can upload a new version.", 403)
    uploaded = request.FILES.get("file")
    if uploaded is None:
        raise ApiError("Choose a file to upload.")
    try:
        document = services.new_version(actor, document, uploaded, request.POST.get("note", ""))
    except ValueError as exc:
        raise ApiError(str(exc)) from None
    document = fetch(WorkspaceDocument, document.pk, queryset=document_queryset(actor))
    return {"document": document_json(document, actor)}, 201


@api("GET")
def document_version_file(request, actor, document_id, number):
    document = visible_document(actor, document_id)
    if number == document.version_number:
        stored, filename = document.file, document.original_filename
    else:
        old = document.versions.filter(number=number).first()
        if old is None:
            raise ApiError("That version does not exist.", 404)
        stored, filename = old.file, old.original_filename
    try:
        handle = stored.open("rb")
    except OSError:
        raise Http404("Document file is unavailable.") from None
    append_audit(actor, "document.download", "document", document.pk, {"title": document.title, "version": number})
    response = FileResponse(handle, as_attachment=True, filename=filename)
    response["X-Content-Type-Options"] = "nosniff"
    return response


def share_json(share):
    return {"id": share.pk, "recipient": share.recipient.display_name, "company": share.recipient.workspace.name,
            "company_code": share.recipient.workspace.company_code, "created_at": share.created_at.isoformat(), "expires_at": share.expires_at.isoformat() if share.expires_at else None,
            "revoked": share.revoked_at is not None}


@api("GET", "POST")
def document_shares(request, actor, document_id):
    document = visible_document(actor, document_id)
    if not (actor.can("documents.manage") or document.owner_id == actor.persona.pk):
        raise ApiError("Only the owner or an administrator can share this document.", 403)
    if request.method == "GET":
        rows = document.shares.filter(revoked_at=None).select_related("recipient__workspace")
        return {"shares": [share_json(s) for s in rows]}
    abuse.limit(actor, "share")
    payload = body(request)
    code = str(payload.get("company_code") or "").strip().upper()
    if code:
        # A company code names the company; an email names the person there, and without one the company's Owner receives it
        email = str(payload.get("email") or "").strip().lower()
        recipient = shares.find_recipient_by_code(code, email, document)
        if recipient is None:
            raise ApiError("No company with that code has " + ("an active person with that email." if email else "an Owner to receive it.") + " Check the code with the other company. Sharing here is for other companies; people in yours use the access settings.")
    else:
        email = text_field(payload, "email", "Email", max_length=254).lower()
        recipient = shares.find_recipient(email, document)
        if recipient is None:
            raise ApiError("No active account with that email exists in another workspace. Sharing here is for people in other companies; people in yours use the access settings.")
    expires = None
    if payload.get("expires_at"):
        try:
            expires = datetime.datetime.combine(datetime.date.fromisoformat(str(payload["expires_at"])), datetime.time(23, 59, 59), tzinfo=datetime.timezone.utc)
        except ValueError:
            raise ApiError("Expiry must look like 2026-12-31.") from None
        if expires <= timezone.now():
            raise ApiError("The expiry date must be in the future.")
    if document.shares.filter(recipient=recipient, revoked_at=None).exists():
        raise ApiError("This document is already shared with that person.", 409)
    share = DocumentShare.objects.create(document=document, recipient=recipient, shared_by=actor.persona, shared_by_label=actor.label, expires_at=expires)
    append_audit(actor, "share.create", "document", document.pk, {"title": document.title, "to": recipient.display_name, "company": recipient.workspace.name, "company_code": recipient.workspace.company_code, "expires_at": expires.isoformat() if expires else None})
    return {"share": share_json(share)}, 201


@api("DELETE")
def document_share_revoke(request, actor, document_id, share_id):
    document = visible_document(actor, document_id)
    if not (actor.can("documents.manage") or document.owner_id == actor.persona.pk):
        raise ApiError("Only the owner or an administrator can stop sharing this document.", 403)
    share = fetch(DocumentShare, share_id, "Share", document.shares.filter(revoked_at=None))
    share.revoked_at = timezone.now()
    share.save(update_fields=["revoked_at"])
    append_audit(actor, "share.revoke", "document", document.pk, {"title": document.title, "to": share.recipient.display_name})
    return {"revoked": True}


@api("GET")
def shared_with_me(request, actor):
    rows = shares.active_shares(actor.persona)
    return {"documents": [{
        "id": s.document_id, "title": s.document.title, "filename": s.document.original_filename, "size_bytes": s.document.size_bytes,
        "from": s.document.workspace.name, "shared_by": s.shared_by_label, "shared_at": s.created_at.isoformat(),
        "expires_at": s.expires_at.isoformat() if s.expires_at else None,
    } for s in rows]}


@api("GET")
def shared_file(request, actor, document_id):
    share = shares.active_shares(actor.persona).filter(document_id=document_id).first()
    if share is None:
        raise ApiError("That document is not shared with you.", 404)
    try:
        handle = share.document.file.open("rb")
    except OSError:
        raise Http404("Document file is unavailable.") from None
    append_audit(actor, "share.download", "document", share.document_id, {"title": share.document.title, "from": share.document.workspace.name})
    response = FileResponse(handle, as_attachment=True, filename=share.document.original_filename)
    response["X-Content-Type-Options"] = "nosniff"
    return response


# ------------------------------------------------------------------ models and chat

@api("GET")
def models_list(request, actor):
    return workspace_catalog(actor.persona.workspace)


def thread_json(thread):
    return {
        "id": thread.pk, "title": thread.title, "provider": thread.provider, "model": thread.model,
        "created_at": thread.created_at.isoformat(), "updated_at": thread.updated_at.isoformat(),
    }


def message_json(message):
    return {
        "id": message.pk, "role": message.kind, "content": message.content, "status": message.status,
        "citations": message.citations, "draft_title": message.draft_title, "provider": message.provider, "model": message.model,
        "response_ms": message.response_ms, "first_token_ms": message.first_token_ms, "rating": message.rating,
        "created_at": message.created_at.isoformat(),
    }


def own_thread(actor, thread_id):
    return fetch(AIThread, thread_id, "Chat", AIThread.objects.filter(owner=actor.persona))


def moderate(actor, text, where):
    """Refuse text that holds credentials or sensitive personal data. Only the kinds found are audited."""
    labels = moderation.scan(text)
    if labels:
        append_audit(actor, "moderation.flag", where, "", {"kinds": labels})
        abuse.strike(actor, "moderation")
        raise ApiError(moderation.message_for(labels), 422, flagged=labels)


def ask_inputs(actor, thread, payload):
    """Validate a question and read the model choice (Auto, or a provider and model). Raises ApiError when the
    question may not be asked."""
    question = text_field(payload, "question", "Question", max_length=4000)
    abuse.limit(actor, "question")
    moderate(actor, question, "chat")
    abuse.injection(actor, question, "chat")
    try:
        usage.check_question(thread.workspace)
    except usage.LimitReached as exc:
        raise ApiError(str(exc), 429) from None
    workspace = thread.workspace
    wanted_provider = payload.get("provider") or workspace.ai_provider or router.AUTO
    wanted_model = payload.get("model") or (workspace.ai_model if not payload.get("provider") else None) or None
    try:
        provider, model = router.normalize(wanted_provider, wanted_model)
    except ValueError as exc:
        raise ApiError(str(exc)) from None
    return question, provider, model


def document_model(actor, thread, provider, model):
    """The model that may read this workspace's documents. Always one the company runs; a cloud choice is refused."""
    try:
        decision = router.decide(thread.workspace, "doc_qa", "", provider, model)
    except router.CloudBlocked as exc:
        append_audit(actor, "ai.cloud_blocked", "chat", thread.pk, {"task": "doc_qa", "provider": provider})
        raise ApiError(str(exc), 403) from None
    if decision.cloud:
        abuse.cloud_budget(actor)
    return decision.provider, decision.model


def ask_in_thread(actor, thread, payload):
    question, provider, model = ask_inputs(actor, thread, payload)
    started = time.perf_counter()
    try:
        template = forms.detect(question)
        if template is not None:
            user_message, reply = extras.draft_in_thread(actor, thread, question, template, provider, model)
        elif meetings.detect(question):
            user_message, reply = meetings.handle_in_thread(actor, thread, question)
        else:
            provider, model = document_model(actor, thread, provider, model)
            user_message, reply = services.ask(actor, thread, question, provider, model)
        reply.response_ms = int((time.perf_counter() - started) * 1000)
        reply.save(update_fields=["response_ms"])
    except providers.ProviderUnavailable as exc:
        raise ApiError(str(exc), 503, provider=provider) from None
    except providers.ProviderFailure as exc:
        raise ApiError(str(exc), 502, provider=provider) from None
    return {"thread": thread_json(thread), "messages": [message_json(user_message), message_json(reply)]}


@api("GET", "POST", perm="chat.use")
def chat_threads(request, actor):
    if request.method == "GET":
        return {"threads": [thread_json(t) for t in AIThread.objects.filter(owner=actor.persona)[:100]]}
    payload = body(request) if request.body and request.content_type == "application/json" else {}
    thread = AIThread.objects.create(owner=actor.persona, workspace_id=actor.workspace_id)
    if "question" not in payload:
        append_audit(actor, "chat.thread.create", "chat", thread.pk)
        return {"thread": thread_json(thread)}, 201
    # Start a chat with its first question; a failed first question leaves no empty chat behind.
    try:
        result = ask_in_thread(actor, thread, payload)
    except ApiError:
        thread.delete()
        raise
    append_audit(actor, "chat.thread.create", "chat", thread.pk)
    return result, 201


@api("GET", "DELETE")
def chat_thread_detail(request, actor, thread_id):
    thread = own_thread(actor, thread_id)
    if request.method == "DELETE":
        append_audit(actor, "chat.thread.delete", "chat", thread.pk, {"title": thread.title})
        thread.delete()
        return {"deleted": True}
    return {"thread": thread_json(thread), "messages": [message_json(m) for m in thread.messages.all()]}


@api("POST", perm="chat.use")
def chat_messages(request, actor, thread_id):
    return ask_in_thread(actor, own_thread(actor, thread_id), body(request))


def _sse(event, data):
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


@api("POST", perm="chat.use")
def chat_messages_stream(request, actor, thread_id):
    """Answer a question as a server-sent event stream: start, token..., then done (or error)."""
    thread = own_thread(actor, thread_id)
    question, provider, model = ask_inputs(actor, thread, body(request))
    if forms.detect(question) is not None or meetings.detect(question):
        # Drafted forms and letters are produced whole, so they arrive as a single event.
        def whole():
            try:
                result = ask_in_thread(actor, thread, {"question": question, "provider": provider, "model": model})
                yield _sse("done", result)
            except ApiError as exc:
                yield _sse("error", {"error": exc.message, "status": exc.status})
        response = StreamingHttpResponse(whole(), content_type="text/event-stream")
    else:
        provider, model = document_model(actor, thread, provider, model)
        sources, audit = services.prepare_ask(actor, question, provider, model)

        def events():
            started = time.perf_counter()
            first, parts = None, []
            yield _sse("start", {"sources": [{"title": c.document.title} for c in sources]})
            try:
                if sources:
                    for piece in providers.stream_answer(provider, model, question, sources):
                        if first is None:
                            first = int((time.perf_counter() - started) * 1000)
                        parts.append(piece)
                        yield _sse("token", {"t": piece})
                text = "".join(parts).strip() if sources else None
                user_message, reply = services.finish_ask(actor, thread, question, provider, model, sources, text, audit, first)
                reply.response_ms = int((time.perf_counter() - started) * 1000)
                reply.save(update_fields=["response_ms"])
                yield _sse("done", {"thread": thread_json(thread), "messages": [message_json(user_message), message_json(reply)]})
            except providers.ProviderUnavailable as exc:
                services.audit_failure(actor, thread, audit, "provider_unavailable")
                yield _sse("error", {"error": str(exc), "status": 503, "provider": provider})
            except providers.ProviderFailure as exc:
                services.audit_failure(actor, thread, audit, "provider_error")
                yield _sse("error", {"error": str(exc), "status": 502, "provider": provider})
            except Exception:
                yield _sse("error", {"error": "The answer could not be completed.", "status": 500})

        response = StreamingHttpResponse(events(), content_type="text/event-stream")
    # no-transform keeps proxies from compressing (and so buffering) the stream
    response["Cache-Control"] = "no-cache, no-transform"
    response["X-Accel-Buffering"] = "no"
    return response


@api("POST", perm="chat.use")
def chat_message_rating(request, actor, thread_id, message_id):
    """Mark an answer helpful (1) or not helpful (-1); null clears the mark."""
    thread = own_thread(actor, thread_id)
    message = fetch(AIMessage, message_id, "Answer", thread.messages.filter(kind="assistant"))
    value = body(request).get("rating")
    if value not in (1, -1, None):
        raise ApiError("Rating must be 1, -1 or null.")
    message.rating = value
    message.rated_at = timezone.now() if value is not None else None
    message.save(update_fields=["rating", "rated_at"])
    append_audit(actor, "chat.rate", "chat", thread.pk, {"message": message.pk, "rating": value})
    return {"message": message_json(message)}


# ------------------------------------------------------------------ team rooms

def rooms_queryset():
    return ws(TeamRoom).select_related("department", "created_by").prefetch_related("members")


def visible_room(actor, room_id):
    room = fetch(TeamRoom, room_id, "Room", rooms_queryset())
    if not AccessScope(actor).can_access_room(room):
        raise ApiError("Room not found.", 404)
    return room


def apply_room_fields(payload, room, actor, *, creating):
    if creating or "name" in payload:
        room.name = text_field(payload, "name", "Room name", max_length=100)
    if "description" in payload:
        room.description = text_field(payload, "description", "Description", max_length=300, required=False)
    if "meeting_assistant" in payload:
        if not isinstance(payload["meeting_assistant"], bool):
            raise ApiError("meeting_assistant must be true or false.")
        room.meeting_assistant = payload["meeting_assistant"]
    scope = payload.get("scope", room.scope if not creating else "workspace")
    if scope not in {v for v, _ in TeamRoom.Scope.choices}:
        raise ApiError("scope must be workspace, department or members.")
    room.scope = scope
    room.department = department_or_none(payload.get("department_id")) if "department_id" in payload or creating else room.department
    if scope == "department" and room.department is None:
        raise ApiError("Choose the department for a department room.")
    if scope != "department":
        room.department = None
    members = None
    if "member_ids" in payload:
        wanted = ids_list(payload["member_ids"], "Members")
        members = list(ws(Membership).filter(pk__in=wanted, status="active"))
        if len(members) != len(wanted):
            raise ApiError("One or more members do not exist.")
    if scope == "members" and creating and members is None:
        members = []
    return members


@api("GET", "POST", org=True)
def team_rooms(request, actor):
    if request.method == "GET":
        scope = AccessScope(actor)
        return {"rooms": [room_json(r, actor) for r in rooms_queryset() if scope.can_access_room(r)]}
    if not actor.can("rooms.create"):
        raise ApiError("This demo role is not allowed to create rooms.", 403)
    payload = body(request)
    room = TeamRoom(created_by=actor.persona, workspace_id=actor.workspace_id)
    members = apply_room_fields(payload, room, actor, creating=True)
    try:
        with transaction.atomic():
            room.save()
            if room.scope == "members":
                room.members.set(set(m.pk for m in members or []) | {actor.persona.pk})
            append_audit(actor, "team.room.create", "team_room", room.pk, {"name": room.name, "scope": room.scope})
    except IntegrityError:
        raise ApiError("A room with that name already exists.", 409) from None
    return {"room": room_json(fetch(TeamRoom, room.pk, queryset=rooms_queryset()), actor)}, 201


@api("PATCH", "DELETE", org=True)
def team_room_detail(request, actor, room_id):
    room = visible_room(actor, room_id)
    if room.is_general or not (actor.can("rooms.view_all") or room.created_by_id == actor.persona.pk):
        raise ApiError("This room cannot be changed by this role.", 403)
    if request.method == "DELETE":
        append_audit(actor, "team.room.delete", "team_room", room.pk, {"name": room.name})
        room.delete()
        return {"deleted": True}
    payload = body(request)
    members = apply_room_fields(payload, room, actor, creating=False)
    try:
        with transaction.atomic():
            room.save()
            if room.scope == "members" and members is not None:
                keep = {room.created_by_id} - {None}
                room.members.set(set(m.pk for m in members) | keep)
            append_audit(actor, "team.room.update", "team_room", room.pk, {"name": room.name, "scope": room.scope})
    except IntegrityError:
        raise ApiError("A room with that name already exists.", 409) from None
    return {"room": room_json(fetch(TeamRoom, room.pk, queryset=rooms_queryset()), actor)}


@api("GET", "POST", org=True)
def team_messages(request, actor, room_id):
    room = visible_room(actor, room_id)
    if request.method == "GET":
        try:
            after = int(request.GET.get("after", "0"))
        except ValueError:
            raise ApiError("after must be a number.") from None
        base = room.messages.select_related("sender__role")
        rows = base.filter(pk__gt=after).order_by("-id")[:200]
        mark_room_read(room, actor)
        recent = timezone.now() - timedelta(seconds=6)
        typing = RoomTyping.objects.filter(room=room, updated_at__gte=recent).exclude(member=actor.persona).select_related("member")
        result = {
            "room": room_json(room, actor), "messages": [room_message_json(m, actor) for m in reversed(list(rows))],
            "server_time": timezone.now().isoformat(), "typing": [t.member.display_name for t in typing],
        }
        if request.GET.get("edited_since"):
            try:
                since = datetime.datetime.fromisoformat(request.GET["edited_since"])
            except ValueError:
                raise ApiError("edited_since must be a timestamp.") from None
            if since.tzinfo is None:
                since = since.replace(tzinfo=datetime.timezone.utc)
            result["edited"] = [room_message_json(m, actor) for m in base.filter(pk__lte=after, edited_at__gt=since)[:100]]
        return result
    if not actor.can("rooms.post"):
        raise ApiError("Your role cannot post in rooms.", 403)
    payload = body(request)
    content = text_field(payload, "content", "Message", max_length=4000)
    abuse.limit(actor, "room_message")
    abuse.repeated(actor, content, "team_room")
    moderate(actor, content, "team_room")
    if room.meeting_assistant and roomai.wants_assistant_text(content):
        abuse.limit(actor, "assistant")
        abuse.injection(actor, content, "team_room")
    message = TeamMessage.objects.create(room=room, sender=actor.persona, sender_label=actor.label, content=content)
    append_audit(actor, "team.message.create", "team_room", room.pk, {"room": room.name, "length": len(content)})
    try:
        meetings.watch_room(room, message)
    except Exception:  # the assistant must never stop a message from being posted
        logging.getLogger(__name__).exception("meeting assistant failed in room %s", room.pk)
    message = TeamMessage.objects.select_related("sender__role").get(pk=message.pk)
    return {"message": room_message_json(message, actor)}, 201


@api("GET", org=True)
def team_unread(request, actor):
    """Total new messages across the rooms this person can open, for the badge on Team chat."""
    scope = AccessScope(actor)
    infos = [unread_info(r, actor) for r in rooms_queryset() if scope.can_access_room(r)]
    return {"unread": sum(i[0] for i in infos), "mentions": sum(i[1] for i in infos)}


@api("POST", org=True)
def team_typing(request, actor, room_id):
    """The browser calls this every few seconds while someone types, so others can see who is writing."""
    room = visible_room(actor, room_id)
    if not actor.can("rooms.post"):
        raise ApiError("Your role cannot post in rooms.", 403)
    abuse.limit(actor, "typing")
    RoomTyping.objects.update_or_create(room=room, member=actor.persona, defaults={"updated_at": timezone.now()})
    return {"ok": True}


@api("PATCH", "DELETE", org=True)
def team_message_edit(request, actor, room_id, message_id):
    """PATCH changes the text of your own message. DELETE removes yours, or a lower role's if you are a Manager or higher."""
    room = visible_room(actor, room_id)
    message = fetch(TeamMessage, message_id, "Message", room.messages.select_related("sender__role"))
    if request.method == "DELETE":
        if not can_delete_message(actor, message):
            raise ApiError("You can delete your own messages. Managers and above can delete messages from lower roles.", 403)
        now = timezone.now()
        message.content, message.deleted_at, message.deleted_by_label, message.edited_at = "", now, actor.label, now
        message.save(update_fields=["content", "deleted_at", "deleted_by_label", "edited_at"])
        append_audit(actor, "team.message.delete", "team_room", room.pk, {
            "room": room.name, "message": message.pk, "author": message.sender_label, "by_other": message.sender_id != actor.persona.pk,
        })
        return {"message": room_message_json(message, actor)}
    abuse.limit(actor, "edit")
    if not can_edit_message(actor, message):
        raise ApiError("You can only edit your own messages.", 403)
    if not actor.can("rooms.post"):
        raise ApiError("Your role cannot post in rooms.", 403)
    content = text_field(body(request), "content", "Message", max_length=4000)
    moderate(actor, content, "team_room")
    if content == message.content:
        return {"message": room_message_json(message, actor)}
    message.content = content
    message.edited_at = timezone.now()
    message.edited_by_label = actor.label
    message.save(update_fields=["content", "edited_at", "edited_by_label"])
    append_audit(actor, "team.message.edit", "team_room", room.pk, {
        "room": room.name, "message": message.pk, "author": message.sender_label, "by_other": message.sender_id != actor.persona.pk, "length": len(content),
    })
    return {"message": room_message_json(message, actor)}


# ------------------------------------------------------------------ directory

@api("GET", "POST", org_write=True)
def departments(request, actor):
    if request.method == "GET":
        return {"departments": [department_json(d) for d in ws(Department).all()]}
    if not actor.can("departments.manage"):
        raise ApiError("You do not have permission to manage departments.", 403)
    payload = body(request)
    department = Department(
        workspace_id=actor.workspace_id,
        name=text_field(payload, "name", "Name", max_length=100),
        description=text_field(payload, "description", "Description", max_length=500, required=False),
        parent=department_or_none(payload.get("parent_id")),
    )
    try:
        department.full_clean()
        department.save()
    except ValidationError as exc:
        raise ApiError("; ".join(m for msgs in exc.message_dict.values() for m in msgs)) from None
    append_audit(actor, "department.create", "department", department.pk, {"name": department.name})
    return {"department": department_json(department)}, 201


@api("PATCH", "DELETE", perm="departments.manage", org_write=True)
def department_detail(request, actor, department_id):
    department = fetch(Department, department_id, "Department")
    if request.method == "DELETE":
        name = department.name
        try:
            department.delete()
        except ProtectedError:
            raise ApiError("This department still has members, documents, rooms or sub-departments.", 409) from None
        append_audit(actor, "department.delete", "department", department_id, {"name": name})
        return {"deleted": True}
    payload = body(request)
    if "name" in payload:
        department.name = text_field(payload, "name", "Name", max_length=100)
    if "description" in payload:
        department.description = text_field(payload, "description", "Description", max_length=500, required=False)
    if "parent_id" in payload:
        department.parent = department_or_none(payload["parent_id"])
    try:
        department.full_clean()
        department.save()
    except ValidationError as exc:
        raise ApiError("; ".join(m for msgs in exc.message_dict.values() for m in msgs)) from None
    append_audit(actor, "department.update", "department", department.pk, {"name": department.name})
    return {"department": department_json(department)}


def apply_member_fields(payload, member, actor):
    """Update an existing member. Rank, scope and the Owner rules are enforced here."""
    if not access.can_manage_member(actor, member):
        raise ApiError("You cannot change this member.", 403)
    if "display_name" in payload:
        member.display_name = text_field(payload, "display_name", "Name", max_length=120)
    if "role" in payload:
        role = ws(WorkspaceRole).filter(code=payload.get("role")).first()
        if role is None:
            raise ApiError("Choose an existing role.")
        if role.pk != member.role_id and not access.can_assign_role(actor, role):
            raise ApiError("You cannot assign a role at or above your own.", 403)
        member.role = role
    if "department_id" in payload:
        department = access.workspace_department(actor, payload["department_id"])
        if department is False:
            raise ApiError("Department not found.", 404)
        if not access.can_place_in(actor, department):
            raise ApiError("You can only place people in departments you manage.", 403)
        member.department = department
    if ("reports_to_id" in payload or "managed_department_ids" in payload) and not actor.can("users.manage"):
        raise ApiError("Only full member managers can change reporting lines or managed departments.", 403)
    if "reports_to_id" in payload:
        boss = None if payload["reports_to_id"] in (None, "") else fetch(Membership, payload["reports_to_id"], "Manager")
        if boss is not None and (boss.pk == member.pk or boss.pk in subordinate_ids(member)):
            raise ApiError("A person cannot report to themselves or to someone below them.")
        member.reports_to = boss
    try:
        member.full_clean(exclude=["username", "role", "department", "reports_to", "user", "workspace"])
    except ValidationError as exc:
        raise ApiError("; ".join(m for msgs in exc.message_dict.values() for m in msgs)) from None


@api("GET", "POST", org_write=True)
def members(request, actor):
    if request.method == "GET":
        return {"members": [member_json(m) for m in members_queryset()]}
    from .auth_views import create_member

    abuse.limit(actor, "invite")
    try:
        usage.check_members(actor.persona.workspace)
    except usage.LimitReached as exc:
        raise ApiError(str(exc), 403) from None
    member, temp = create_member(request, actor)
    return {"member": member_json(fetch(Membership, member.pk, queryset=members_queryset())), "temp_password": temp}, 201


@api("PATCH", org_write=True)
def member_detail(request, actor, member_id):
    member = fetch(Membership, member_id, "Member", members_queryset())
    payload = body(request)
    managed = None
    if "managed_department_ids" in payload:
        managed = ids_list(payload["managed_department_ids"], "Managed departments")
    with transaction.atomic():
        apply_member_fields(payload, member, actor)
        member.save()
        if managed is not None:
            member.managed_departments.set(ws(Department).filter(pk__in=managed))
        append_audit(actor, "member.update", "member", member.pk, {
            "username": member.username, "role": member.role.code,
            "department": member.department.name if member.department else "",
        })
    return {"member": member_json(fetch(Membership, member.pk, queryset=members_queryset()))}


def parse_permissions(payload, actor):
    permissions = payload.get("permissions", [])
    known = {k for k, _l, _d in PERMISSION_ROWS}
    if not isinstance(permissions, list) or not all(isinstance(p, str) and p in known for p in permissions):
        raise ApiError("permissions must be a list of known permission keys.")
    permissions = sorted(set(permissions))
    if not can_assign_permissions(actor, permissions):
        raise ApiError("You cannot grant permissions you do not hold.", 403)
    return permissions


@api("GET", "POST", org_write=True)
def roles(request, actor):
    if request.method == "GET":
        return {"roles": [role_json(r) for r in ws(WorkspaceRole).all()]}
    if not actor.can("roles.edit"):
        raise ApiError("This demo role is not allowed to manage roles.", 403)
    payload = body(request)
    name = text_field(payload, "name", "Name", max_length=80)
    code = slugify(text_field(payload, "code", "Code", max_length=40, required=False) or name)[:40]
    if not code:
        raise ApiError("Code must contain letters or digits.")
    try:
        rank = payload.get("rank", min(40, actor.role.rank - 1))
        if not isinstance(rank, int) or isinstance(rank, bool) or not 1 <= rank < actor.role.rank:
            raise ApiError("Rank must be below your own.", 403)
        role = WorkspaceRole.objects.create(
            workspace_id=actor.workspace_id, rank=rank, code=code, name=name,
            description=text_field(payload, "description", "Description", max_length=500, required=False),
            permissions=parse_permissions(payload, actor),
        )
    except IntegrityError:
        raise ApiError("A role with that code already exists.", 409) from None
    append_audit(actor, "role.create", "role", role.pk, {"code": role.code, "permissions": role.permissions})
    return {"role": role_json(role)}, 201


@api("PATCH", "DELETE", perm="roles.edit", org_write=True)
def role_detail(request, actor, role_id):
    role = fetch(WorkspaceRole, role_id, "Role")
    if request.method == "DELETE":
        if role.is_system or role.personas.exists() or role.document_grants.exists():
            raise ApiError("Built-in roles and roles in use cannot be deleted.", 409)
        append_audit(actor, "role.delete", "role", role.pk, {"code": role.code})
        role.delete()
        return {"deleted": True}
    payload = body(request)
    if role.is_system or role.rank >= actor.role.rank:
        raise ApiError("Built-in roles and roles at or above your own cannot be edited.", 409)
    if "name" in payload:
        role.name = text_field(payload, "name", "Name", max_length=80)
    if "description" in payload:
        role.description = text_field(payload, "description", "Description", max_length=500, required=False)
    if "permissions" in payload:
        role.permissions = parse_permissions(payload, actor)
    role.save()
    append_audit(actor, "role.update", "role", role.pk, {"code": role.code, "permissions": role.permissions})
    return {"role": role_json(role)}


# ------------------------------------------------------------------ audit

def page_params(request):
    try:
        limit = min(max(int(request.GET.get("limit", "100")), 1), 500)
        before = int(request.GET.get("before", "0"))
    except ValueError:
        raise ApiError("limit and before must be numbers.") from None
    return limit, before


def paged_events(queryset, limit, before):
    if before:
        queryset = queryset.filter(sequence__lt=before)
    rows = list(queryset.order_by("-sequence")[: limit + 1])
    more = len(rows) > limit
    rows = rows[:limit]
    return {
        "events": [audit_json(e) for e in rows],
        "next_before": rows[-1].sequence if more else None,
    }


def filtered_audit(request):
    """The workspace's audit rows narrowed by ?type=, ?from=, ?to= (dates) and ?q= (person or event)."""
    queryset = ws(AuditEvent).all()
    if request.GET.get("type"):
        queryset = queryset.filter(event_type__startswith=request.GET["type"][:60])
    for key, lookup in (("from", "timestamp__date__gte"), ("to", "timestamp__date__lte")):
        raw = request.GET.get(key)
        if raw:
            try:
                queryset = queryset.filter(**{lookup: datetime.date.fromisoformat(raw)})
            except ValueError:
                raise ApiError("Dates must look like 2026-11-30.") from None
    needle = request.GET.get("q", "").strip()[:80]
    if needle:
        queryset = queryset.filter(Q(actor_label__icontains=needle) | Q(event_type__icontains=needle) | Q(object_type__icontains=needle))
    return queryset


@api("GET", perm="audit.view")
def audit_list(request, actor):
    limit, before = page_params(request)
    result = paged_events(filtered_audit(request), limit, before)
    result["total"] = ws(AuditEvent).count()
    return result


@api("GET")
def my_activity(request, actor):
    """Everything the signed-in person did in this workspace. Open to every role, never shows anyone else."""
    limit, before = page_params(request)
    queryset = filtered_audit(request).filter(actor=actor.persona)
    result = paged_events(queryset, limit, before)
    result["total"] = ws(AuditEvent).filter(actor=actor.persona).count()
    return result


def _safe_cell(value):
    """Spreadsheet programs run cells that start with = + - or @, so those get a leading apostrophe."""
    text = "" if value is None else str(value)
    return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text


@api("GET", perm="audit.view")
def audit_export(request, actor):
    """Download the matching audit rows (newest first, at most 20,000) as CSV. The export is itself recorded."""
    rows = list(filtered_audit(request).order_by("-sequence")[:20000])
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["sequence", "time_utc", "person", "role", "department", "ip_address", "device", "event", "object_type", "object_id", "details", "previous_hash", "event_hash"])
    for e in rows:
        writer.writerow([e.sequence, e.timestamp.isoformat(), _safe_cell(e.actor_label), _safe_cell(e.actor_role), _safe_cell(e.actor_department),
                         _safe_cell(e.details.get("ip", "")), _safe_cell(e.details.get("device", "")), e.event_type, e.object_type, _safe_cell(e.object_id), _safe_cell(json.dumps(e.details, sort_keys=True)), e.previous_hash, e.event_hash])
    append_audit(actor, "audit.export", "audit", "", {"rows": len(rows), "filters": {k: request.GET.get(k, "") for k in ("type", "from", "to", "q")}})
    response = HttpResponse(buffer.getvalue(), content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="audit-{datetime.date.today().isoformat()}.csv"'
    return response


@api("GET", perm="audit.view")
def audit_summary(request, actor):
    totals, searches, uploads, shares = people_summary(actor.workspace_id)
    people = []
    for member in members_queryset():
        row = totals.get(member.pk)
        people.append({
            **member_json(member),
            "events": row["total"] if row else 0,
            "last_active": row["last"].isoformat() if row else None,
            "searches": searches.get(member.pk, 0),
            "uploads": uploads.get(member.pk, 0),
            "shares": shares.get(member.pk, 0),
        })
    head = ws(AuditEvent).order_by("-sequence").first()
    return {
        "people": people,
        "total_events": ws(AuditEvent).count(),
        "head_hash": head.event_hash if head else None,
    }


@api("GET", perm="audit.view")
def audit_user_history(request, actor, member_id):
    member = fetch(Membership, member_id, "Member", members_queryset())
    if not can_view_member(actor, member):
        raise ApiError("You can only open timelines for yourself and the people below you.", 403)
    limit, before = page_params(request)
    result = paged_events(ws(AuditEvent).filter(actor=member), limit, before)
    result["total"] = ws(AuditEvent).filter(actor=member).count()
    result["user"] = member_json(member)
    if not before:
        append_audit(actor, "audit.history.view", "member", member.pk, {"viewed": member.display_name})
    return result


@api("GET", perm="audit.view")
def audit_verify(request, actor):
    valid, checked, first_invalid, head = verify_chain(actor.workspace_id)
    append_audit(actor, "audit.verify", "audit", "chain", {"valid": valid, "events_checked": checked})
    return {"valid": valid, "events_checked": checked, "first_invalid_sequence": first_invalid, "head_hash": head}


# ------------------------------------------------------------------ notes

def note_json(note):
    return {
        "id": note.pk, "title": note.title, "body": note.body, "pinned": note.pinned,
        "created_at": note.created_at.isoformat(), "updated_at": note.updated_at.isoformat(),
    }


def apply_note_fields(payload, note):
    if "title" in payload:
        note.title = text_field(payload, "title", "Title", max_length=160, required=False)
    if "body" in payload:
        note.body = text_field(payload, "body", "Note", max_length=20000, required=False)
    if "pinned" in payload:
        if not isinstance(payload["pinned"], bool):
            raise ApiError("Pinned must be true or false.")
        note.pinned = payload["pinned"]


@api("GET", "POST")
def notes(request, actor):
    if request.method == "GET":
        return {"notes": [note_json(n) for n in Note.objects.filter(owner=actor.persona)[:500]]}
    if Note.objects.filter(owner=actor.persona).count() >= 500:
        raise ApiError("You have reached the limit of 500 notes. Delete one first.", 409)
    note = Note(owner=actor.persona)
    apply_note_fields(body(request), note)
    note.save()
    return {"note": note_json(note)}, 201


@api("PATCH", "DELETE")
def note_detail(request, actor, note_id):
    note = fetch(Note, note_id, "Note", Note.objects.filter(owner=actor.persona))
    if request.method == "DELETE":
        note.delete()
        return {"deleted": True}
    apply_note_fields(body(request), note)
    note.save()
    return {"note": note_json(note)}


# ------------------------------------------------------------------ announcements

def announcement_json(item):
    return {
        "id": item.pk, "title": item.title, "body": item.body, "level": item.level,
        "pinned": item.pinned, "author": item.author_label, "created_at": item.created_at.isoformat(),
    }


def apply_announcement_fields(payload, item, *, creating):
    if creating or "title" in payload:
        item.title = text_field(payload, "title", "Title", max_length=160)
    if "body" in payload:
        item.body = text_field(payload, "body", "Message", max_length=4000, required=False)
    if "level" in payload:
        if payload["level"] not in Announcement.Level.values:
            raise ApiError("Level must be info or important.")
        item.level = payload["level"]
    if "pinned" in payload:
        if not isinstance(payload["pinned"], bool):
            raise ApiError("Pinned must be true or false.")
        item.pinned = payload["pinned"]


@api("GET", "POST", org=True)
def announcements(request, actor):
    if request.method == "GET":
        return {"announcements": [announcement_json(a) for a in ws(Announcement).all()[:200]]}
    if not actor.can("announcements.manage"):
        raise ApiError("You do not have permission to post announcements.", 403)
    item = Announcement(author=actor.persona, author_label=actor.label, workspace_id=actor.workspace_id)
    apply_announcement_fields(body(request), item, creating=True)
    item.save()
    append_audit(actor, "announcement.create", "announcement", item.pk, {"title": item.title, "level": item.level})
    return {"announcement": announcement_json(item)}, 201


@api("PATCH", "DELETE", perm="announcements.manage", org=True)
def announcement_detail(request, actor, announcement_id):
    item = fetch(Announcement, announcement_id, "Announcement")
    if request.method == "DELETE":
        title = item.title
        item.delete()
        append_audit(actor, "announcement.delete", "announcement", announcement_id, {"title": title})
        return {"deleted": True}
    apply_announcement_fields(body(request), item, creating=False)
    item.save()
    append_audit(actor, "announcement.update", "announcement", item.pk, {"title": item.title})
    return {"announcement": announcement_json(item)}


# ------------------------------------------------- forms, attendance and account

_extra = extras.register(api, ApiError, body, text_field, fetch)
form_templates = _extra["form_templates"]
form_generate = _extra["form_generate"]
form_docx = _extra["form_docx"]
form_custom = _extra["form_custom"]
form_custom_detail = _extra["form_custom_detail"]
form_letterhead = _extra["form_letterhead"]
attendance = _extra["attendance"]
attendance_check = _extra["attendance_check"]
attendance_evaluate = _extra["attendance_evaluate"]
attendance_qr = _extra["attendance_qr"]
account = _extra["account"]
account_export = _extra["account_export"]
