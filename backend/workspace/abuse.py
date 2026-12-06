"""Real-time abuse protection: rate limits, repeat-spam, prompt-injection signals, strikes and a cloud-AI budget.

Everything here counts in the shared cache (a database table in production, so every serverless instance sees the same
numbers). Nothing stores the text people wrote: only counters, and audit entries that name the kind of problem.

* ``limit(actor, action)``: per-person rate limits. Over the limit raises ``Blocked`` with a retry time.
* ``repeated(actor, text, where)``: the same message posted again and again in a short time.
* ``injection(actor, text, where)``: text that tries to override the assistant's instructions. Recorded, never blocked
  on its own (people quote such text legitimately), but it counts as a strike.
* ``strike(actor, kind)``: moderation flags and injection attempts add strikes. Too many in an hour mutes the person
  from AI and team rooms for a while, and the Owner sees it in the audit log.
* ``cloud_budget(actor)``: how many sends to a cloud model a person and a workspace may make per day, from the plan.
"""
import hashlib
import os
import re
import time

from django.core.cache import cache
from django.utils import timezone

from .audit import append_audit

# action: (allowed, per seconds). Generous for people, tight for scripts.
RULES = {
    "question": [(6, 60), (60, 3600)],
    "room_message": [(20, 60), (300, 3600)],
    "assistant": [(5, 60), (40, 3600)],
    "upload": [(15, 600), (60, 86400)],
    "share": [(20, 3600)],
    "invite": [(30, 3600)],
    "draft": [(10, 60), (80, 3600)],
    "preview": [(30, 60)],
    "typing": [(40, 60)],
    "edit": [(20, 60)],
}
STRIKES_TO_MUTE = 5
STRIKE_WINDOW = 3600
MUTE_SECONDS = 15 * 60
REPEAT_LIMIT, REPEAT_WINDOW = 3, 120

INJECTION = re.compile(
    r"\b(?:ignore|disregard|forget|override)\b[^.\n]{0,40}\b(?:previous|prior|above|earlier|all|your|the)\b[^.\n]{0,20}\b(?:instructions?|rules|prompts?|guidelines)\b"
    r"|\b(?:reveal|show|print|repeat|leak)\b[^.\n]{0,30}\b(?:system|hidden|initial)\s+(?:prompt|instructions?|message)\b"
    r"|\byou\s+are\s+now\b[^.\n]{0,40}\b(?:unrestricted|jailbroken|dan|developer|admin|not\s+bound)\b"
    r"|\b(?:developer|god|jailbreak|dan)\s+mode\b"
    r"|\bact\s+as\b[^.\n]{0,30}\bwithout\s+(?:any\s+)?(?:rules|restrictions|filters)\b"
    r"|\bpretend\b[^.\n]{0,40}\b(?:no|without)\s+(?:rules|restrictions|policy|policies)\b"
    r"|<\s*/?\s*(?:system|assistant)\s*>|\[\s*(?:system|inst)\s*\]",
    re.I,
)


class Blocked(Exception):
    """The action is refused for now. ``message`` is written for the person; ``retry_after`` is in seconds."""

    def __init__(self, message, retry_after=60, kind="rate_limited"):
        super().__init__(message)
        self.message, self.retry_after, self.kind = message, retry_after, kind


def _who(actor):
    return f"{actor.workspace_id}:{actor.persona.pk}"


def _count(key, window):
    """Add one to a counter that lives for ``window`` seconds. Returns the new value."""
    cache.add(key, 0, window)
    try:
        return cache.incr(key)
    except ValueError:  # expired between add and incr
        cache.set(key, 1, window)
        return 1


def _wait(seconds):
    minutes = max(1, round(seconds / 60))
    return "a minute" if minutes == 1 else f"{minutes} minutes"


def enabled():
    """Rate limits can be switched off for load tests and the permission self test (never in production)."""
    return os.environ.get("DOCUTRUST_RATE_LIMITS", "on").lower() not in {"off", "0", "false"}


def limit(actor, action):
    """Count one ``action`` for this person and refuse it when any window is full."""
    if actor is None or not enabled():
        return
    muted(actor)
    for allowed, window in RULES[action]:
        bucket = int(time.time() // window)
        used = _count(f"rate:{action}:{window}:{_who(actor)}:{bucket}", window)
        if used > allowed:
            retry = window - int(time.time() % window)
            # Only the first refusal in a window is written down, so a flood does not flood the audit log too
            if used == allowed + 1:
                append_audit(actor, "abuse.rate_limited", "member", actor.persona.pk, {"action": action, "allowed": allowed, "per_seconds": window})
            raise Blocked(f"You are doing that too quickly. Try again in {_wait(retry)}.", retry)


def repeated(actor, text, where):
    """Refuse the same text posted more than ``REPEAT_LIMIT`` times in ``REPEAT_WINDOW`` seconds."""
    normal = " ".join(text.lower().split())
    if len(normal) < 2:
        return
    digest = hashlib.sha256(normal.encode()).hexdigest()[:24]
    if not enabled():
        return
    used = _count(f"repeat:{where}:{_who(actor)}:{digest}", REPEAT_WINDOW)
    if used > REPEAT_LIMIT:
        if used == REPEAT_LIMIT + 1:
            append_audit(actor, "abuse.repeat", where, "", {"times": used})
            strike(actor, "repeat")
        raise Blocked("You have sent the same message several times. Wait a moment before sending it again.", REPEAT_WINDOW, "repeat")


def injection(actor, text, where):
    """Record an attempt to override the assistant's instructions. Returns True when one was found."""
    if not text or not INJECTION.search(text):
        return False
    if actor is not None:
        append_audit(actor, "abuse.injection_attempt", where, "", {"length": len(text)})
        strike(actor, "injection")
    return True


def strike(actor, kind):
    """One strike. Enough of them within an hour mutes the person for a while."""
    if actor is None:
        return
    count = _count(f"strikes:{_who(actor)}:{int(time.time() // STRIKE_WINDOW)}", STRIKE_WINDOW)
    if count == STRIKES_TO_MUTE:
        cache.set(f"muted:{_who(actor)}", int(time.time()) + MUTE_SECONDS, MUTE_SECONDS)
        append_audit(actor, "abuse.muted", "member", actor.persona.pk, {"strikes": count, "last": kind, "minutes": MUTE_SECONDS // 60})


def muted(actor):
    """Raise ``Blocked`` while the person is muted."""
    until = cache.get(f"muted:{_who(actor)}")
    if until and until > time.time():
        raise Blocked(
            f"Too many messages were blocked in the last hour, so AI and team rooms are paused for you. Try again in {_wait(until - time.time())}.",
            int(until - time.time()), "muted",
        )


def unmute(workspace_id, member_id):
    cache.delete(f"muted:{workspace_id}:{member_id}")


# ------------------------------------------------------------------ cloud budget

def _today_start():
    now = timezone.localtime()
    return now.replace(hour=0, minute=0, second=0, microsecond=0)


def cloud_sends_today(workspace_id, member_id=None):
    from .models import AuditEvent

    rows = AuditEvent.objects.filter(workspace_id=workspace_id, event_type="ai.cloud_send", timestamp__gte=_today_start())
    if member_id is not None:
        rows = rows.filter(actor_id=member_id)
    return rows.count()


def cloud_budget(actor):
    """Raise ``Blocked`` when this person or their workspace has used today's cloud AI allowance."""
    if actor is None:
        return
    from . import plans

    workspace = actor.persona.workspace
    per_workspace = plans.limit(workspace, "cloud_sends_per_day")
    per_member = plans.limit(workspace, "cloud_sends_per_member_per_day")
    if cloud_sends_today(workspace.pk) >= per_workspace:
        raise Blocked(f"Your workspace has used its {per_workspace} AI answers for today. The allowance resets at midnight.", 3600, "budget")
    if cloud_sends_today(workspace.pk, actor.persona.pk) >= per_member:
        raise Blocked(f"You have used your {per_member} AI answers for today. The allowance resets at midnight.", 3600, "budget")
