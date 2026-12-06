"""Append-only audit trail helpers."""

import re
from contextvars import ContextVar

from django.db.models import Count, Max

from .models import GENESIS_HASH, AuditEvent, audit_digest


# Where the current request came from: set by the API layer, so every event written during a request says where it happened
ORIGIN = ContextVar("audit_origin", default=None)

_BROWSERS = (("Edg/", "Edge"), ("OPR/", "Opera"), ("Firefox/", "Firefox"), ("Chrome/", "Chrome"), ("Safari/", "Safari"))
_SYSTEMS = (("Android", "Android"), ("iPhone", "iOS"), ("iPad", "iPadOS"), ("Windows", "Windows"), ("Mac OS X", "macOS"), ("Linux", "Linux"))


def describe_device(user_agent):
    """A short label such as "Chrome on Windows" from a User-Agent header. Unknown clients are named plainly."""
    agent = user_agent or ""
    browser = next((name for mark, name in _BROWSERS if mark in agent), "")
    system = next((name for mark, name in _SYSTEMS if mark in agent), "")
    if browser and system:
        return f"{browser} on {system}"
    if browser or system:
        return browser or system
    clean = re.sub(r"[^\w ./-]", "", agent)[:40]
    return clean or "Unknown device"


def append_audit(actor, event_type, object_type="", object_id="", details=None, workspace_id=None):
    """Record one event in the actor's workspace chain. ``actor`` may be None for platform events."""
    persona = actor.persona if actor else None
    details = dict(details or {})
    origin = ORIGIN.get()
    if origin:
        # The address and device are part of the hashed details, so editing them later breaks the chain like any other edit
        details.setdefault("ip", origin[0])
        details.setdefault("device", origin[1])
    return AuditEvent.objects.create(
        workspace_id=persona.workspace_id if persona else workspace_id,
        actor=persona,
        actor_label=persona.display_name if persona else "System",
        actor_role=persona.role.name if persona else "System",
        actor_department=persona.department.name if persona and persona.department else "",
        event_type=event_type,
        object_type=object_type,
        object_id="" if object_id is None else str(object_id),
        details=details,
    )


def verify_chain(workspace_id=None):
    """Recompute every hash of one workspace chain. Returns (valid, checked, first_invalid_sequence, head_hash)."""
    previous_hash, checked = GENESIS_HASH, 0
    for expected, event in enumerate(AuditEvent.objects.filter(workspace_id=workspace_id).order_by("sequence").iterator(), start=1):
        if (
            event.sequence != expected
            or event.previous_hash != previous_hash
            or event.event_hash != audit_digest(event)
        ):
            return False, checked, event.sequence, previous_hash
        previous_hash = event.event_hash
        checked += 1
    return True, checked, None, previous_hash


SEARCH_TYPES = ("chat.question", "document.search")
UPLOAD_TYPES = ("document.upload",)
SHARE_TYPES = ("document.access.update",)


def people_summary(workspace_id):
    """Per-person activity counts used by the audit overview."""
    rows = {
        row["actor"]: row
        for row in AuditEvent.objects.filter(workspace_id=workspace_id).exclude(actor=None)
        .values("actor")
        .annotate(total=Count("id"), last=Max("timestamp"))
    }

    def counts(types):
        return {
            row["actor"]: row["n"]
            for row in AuditEvent.objects.filter(workspace_id=workspace_id, event_type__in=types, actor__isnull=False)
            .values("actor")
            .annotate(n=Count("id"))
        }

    searches, uploads, shares = counts(SEARCH_TYPES), counts(UPLOAD_TYPES), counts(SHARE_TYPES)
    return rows, searches, uploads, shares
