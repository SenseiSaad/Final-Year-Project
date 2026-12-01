"""Chooses which model handles each job, from what the job reads, what the Owner allows and how fast each model is.

Two modes (``providers.ai_mode``). The rules below are "private" mode. In "cloud" mode (the beta setting, and the default
on Vercel) Gemini handles every job, documents included; a local model is used only when it is installed and the Owner
chose "privacy first", the text looks sensitive, or a person picked it. The workspace's cloud switch still turns it all off,
and every send is still audited.

The rules, strongest first:

1. A job that reads stored documents always runs on a local model. Nothing the Owner or a person chooses can change that.
2. A job that only reads text typed in this request may use a cloud model, but only when all of these hold:
   the workspace allows cloud models, the Owner switched that task on, the priority is not "privacy first",
   and the text shows no sign of personal or confidential content.
3. Among the models still allowed, "balanced" prefers the better writer (cloud) and "speed" prefers whichever
   has answered fastest lately.
4. Every send to a cloud model is written to the audit log (what task, which model, how many characters, never the text).

To route a new job, add a row to TASKS and call ``run`` (or ``decide`` when the call is made elsewhere).
Jobs that read team chat should be given their own data class and a per-room opt-in before they use a cloud model.
"""
import re
import statistics
import threading
import time
from collections import deque
from dataclasses import dataclass

from . import moderation, providers
from .audit import append_audit

AUTO = "auto"
PRIORITIES = {
    "privacy": "Privacy first",
    "balanced": "Balanced",
    "speed": "Speed first",
}
DEFAULT_PRIORITY = "balanced"

# data: what the job reads. "document" text comes from stored files; "typed" is only what the person typed now.
TASKS = {
    "doc_qa": {"label": "Answer questions from documents", "data": "document"},
    "form_draft": {"label": "Draft forms and letters from typed details", "data": "typed"},
    # Team chat jobs only run in rooms where someone switched the AI assistant on
    "room_meeting": {"label": "Read a room to book the meetings people agree on", "data": "chat"},
    "room_assist": {"label": "Answer @assistant requests in a room", "data": "chat"},
}
DATA_LABELS = {"document": "Stored documents", "typed": "Text typed in the request", "chat": "Messages in a team room"}


class CloudBlocked(Exception):
    """A cloud model was asked to handle something that must stay on the server."""


@dataclass(frozen=True)
class Decision:
    provider: str
    model: str
    cloud: bool
    reason: str


# ------------------------------------------------------------------ what is in the text

EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
PHONE = re.compile(r"(?<!\d)\+?\d(?:[\s().-]?\d){8,}(?!\d)")
CONFIDENTIAL = re.compile(
    r"\b(?:salary|salaries|payroll|bonus|medical|diagnos\w+|hospital|therapy|pregnan\w+|disciplin\w+|terminat\w+|"
    r"dismiss\w+|lawsuit|legal|harass\w+|grievance|confidential|passport|visa|bank|tax|nda)\b",
    re.I,
)


def sensitivity(text):
    """What in the text calls for keeping it on the server. Empty when nothing was found."""
    found = list(moderation.scan(text))
    if EMAIL.search(text):
        found.append("an email address")
    if PHONE.search(text):
        found.append("a phone or ID number")
    if CONFIDENTIAL.search(text):
        found.append("confidential subject matter")
    return found


# ------------------------------------------------------------------ how fast each model has been

_lock = threading.Lock()
_latency = {}


def note_latency(provider, milliseconds):
    with _lock:
        _latency.setdefault(provider, deque(maxlen=20)).append(milliseconds)


def median_ms(provider):
    with _lock:
        samples = list(_latency.get(provider, ()))
    return statistics.median(samples) if samples else None


# ------------------------------------------------------------------ the decision

def _blocker(workspace, task, text, has_cloud):
    """Why this job may not use a cloud model, or '' when it may."""
    if workspace is None:
        return "There is no signed-in person to record the send against."
    if not workspace.allow_cloud:
        return "Cloud models are turned off for this workspace."
    if task not in (workspace.cloud_tasks or []):
        return "The Owner has not allowed cloud models for this task."
    if (workspace.ai_priority or DEFAULT_PRIORITY) == "privacy":
        return "The workspace is set to privacy first."
    kinds = sensitivity(text or "")
    if kinds:
        return "Kept on this server because the text looks like it holds " + " and ".join(kinds) + "."
    if not has_cloud:
        return "No cloud model is set up on the server."
    return ""


def _decide_cloud_mode(workspace, spec, text, wanted, clouds, local, use):
    """Beta: Gemini for everything, unless the Owner turned cloud off or asked for privacy first."""
    if workspace is None:
        return use(local, False, "There is no signed-in person to record the send against.")
    if not workspace.allow_cloud:
        return use(local, False, "Cloud models are turned off for this workspace.")
    priority = workspace.ai_priority or DEFAULT_PRIORITY
    if priority == "privacy":
        return use(local, False, "The workspace is set to privacy first.")
    if not clouds:
        return use(local, False, "No cloud model is set up on the server.")
    cloud = wanted if (wanted is not None and wanted["available"]) else clouds[0]
    if wanted is cloud:
        return use(cloud, True, f"You chose {cloud['label']}.")
    if local["available"]:
        # A local model only exists here because someone installed it, so it keeps what looks private
        kinds = sensitivity(text or "") if spec["data"] != "document" else []
        if kinds:
            return use(local, False, "Kept on this server because the text looks like it holds " + " and ".join(kinds) + ".")
        if priority == "speed":
            local_ms, cloud_ms = median_ms("local"), median_ms(cloud["id"]) or 1500
            if local_ms is not None and local_ms <= cloud_ms:
                return use(local, False, f"Speed first: the local model has been answering in about {local_ms / 1000:.1f}s.")
    return use(cloud, True, f"Beta: {cloud['label']} handles this job.")


def normalize(requested, model=None):
    """A client's provider choice as (provider, model): Auto stays "auto", anything else must be offered by the server."""
    requested = (requested or "").strip().lower()
    if requested in ("", AUTO):
        return AUTO, ""
    provider, model, _info = providers.resolve_selection(requested, model)
    return provider, model


def decide(workspace, task, text="", requested=None, model=None):
    """Pick the provider and model for one job. Raises ValueError for an unknown provider and CloudBlocked when a
    stored-document job was told to use a cloud model."""
    spec = TASKS[task]
    entries = {p["id"]: p for p in providers.provider_catalog()["providers"]}
    requested = (requested or "").strip().lower()
    if requested == AUTO:
        requested = ""
    wanted = entries.get(requested)
    if requested and wanted is None:
        raise ValueError("Unsupported provider. Choose auto, local, gemini or hosted.")
    local = entries["local"]
    clouds = [p for p in entries.values() if p["kind"] == "cloud" and p["available"]]

    def use(info, cloud, reason):
        chosen = model if (model and wanted is info and model in info["models"]) else info["default_model"]
        return Decision(info["id"], chosen, cloud, reason)

    cloud_mode = providers.ai_mode() == "cloud"
    if wanted is not None and wanted["kind"] == "local":
        return use(wanted, False, "You chose the local model.")
    if cloud_mode:
        return _decide_cloud_mode(workspace, spec, text, wanted, clouds, local, use)

    if spec["data"] == "document":
        if wanted is not None and wanted["kind"] == "cloud":
            raise CloudBlocked("Questions about documents are answered on the workspace server only. Choose Auto or Local.")
        return use(wanted or local, False, "Document passages never leave the workspace server.")

    blocker = _blocker(workspace, task, text, bool(clouds))
    if blocker:
        return use(local, False, blocker)

    priority = workspace.ai_priority or DEFAULT_PRIORITY
    cloud = wanted if (wanted is not None and wanted["available"]) else clouds[0]
    if wanted is cloud:
        return use(cloud, True, f"You chose {cloud['label']} and nothing in the text needs to stay on the server.")
    if not local["available"]:
        return use(cloud, True, "The local model is not reachable, and nothing in the text needs to stay on the server.")
    if priority == "speed":
        local_ms, cloud_ms = median_ms("local"), median_ms(cloud["id"]) or 1500
        if local_ms is not None and local_ms <= cloud_ms:
            return use(local, False, f"Speed first: the local model has been answering in about {local_ms / 1000:.1f}s.")
        return use(cloud, True, f"Speed first: {cloud['label']} is expected to answer faster than the local model.")
    return use(cloud, True, f"Balanced: plain typed text with nothing sensitive goes to {cloud['label']} for better wording.")


def run(actor, task, system, prompt, requested=None, model=None, scan=None, temperature=0.1):
    """Route one job, call the chosen model, and audit the send if it left the server. Returns (text, Decision).
    Raises the provider's own errors when no allowed model could answer."""
    workspace = actor.persona.workspace if actor else None
    decision = decide(workspace, task, prompt if scan is None else scan, requested, model)
    if decision.cloud:
        from . import abuse

        try:
            abuse.cloud_budget(actor)
        except abuse.Blocked as exc:
            raise providers.ProviderUnavailable(decision.provider, exc.message) from None
        append_audit(actor, "ai.cloud_send", "ai", "", {
            "task": task, "provider": decision.provider, "model": decision.model,
            "characters": len(system) + len(prompt), "why": decision.reason,
        })
    started = time.perf_counter()
    try:
        text = providers.generate_text(decision.provider, decision.model, system, prompt, temperature=temperature)
    except (providers.ProviderUnavailable, providers.ProviderFailure):
        if not decision.cloud:
            raise
        # A failed cloud call falls back to the server's own model, never the other way round
        local = next(p for p in providers.provider_catalog()["providers"] if p["id"] == "local")
        decision = Decision("local", local["default_model"], False, f"{decision.provider} did not answer, so the local model was used.")
        started = time.perf_counter()
        text = providers.generate_text(decision.provider, decision.model, system, prompt, temperature=temperature)
    note_latency(decision.provider, int((time.perf_counter() - started) * 1000))
    return text, decision


# ------------------------------------------------------------------ what the Owner sees

def policy(workspace):
    """Where each job runs right now and why, plus anything the Owner should fix or know."""
    entries = {p["id"]: p for p in providers.provider_catalog()["providers"]}
    allowed = set(workspace.cloud_tasks or [])
    cloud_mode = providers.ai_mode() == "cloud"
    rows = []
    for task, spec in TASKS.items():
        decision = decide(workspace, task, "")
        # With no text to inspect, show where an ordinary, non-sensitive request would go
        rows.append({
            "id": task,
            "label": spec["label"],
            "data": spec["data"],
            "data_label": DATA_LABELS[spec["data"]],
            "can_use_cloud": spec["data"] != "document" and not cloud_mode,
            "cloud_allowed": cloud_mode or task in allowed,
            "runs_on": entries[decision.provider]["label"],
            "model": decision.model,
            "cloud": decision.cloud,
            "reason": decision.reason,
        })
    notes = []
    local = entries["local"]
    if cloud_mode:
        notes.append({"tone": "info", "text": "Beta mode: Gemini handles every job, including questions about documents and team rooms with the AI assistant on. The task switches only apply in private mode. A local model is used only if it is installed and you choose privacy first."})
    elif not local["available"]:
        notes.append({"tone": "warn", "text": local["note"] or "The local model is not ready, so questions about documents cannot be answered."})
    if cloud_mode and not any(p["kind"] == "cloud" and p["available"] for p in entries.values()):
        notes.append({"tone": "warn", "text": "Beta mode is on but Gemini is not set up. Set DOCUTRUST_GEMINI_API_KEY on the server."})
    gemini = entries.get("gemini")
    cloud_ready = [p for p in entries.values() if p["kind"] == "cloud" and p["available"]]
    if allowed and not cloud_ready and not cloud_mode:
        notes.append({"tone": "warn", "text": "Cloud tasks are switched on but no cloud model is set up, so they run on the local model."})
    if gemini and gemini["available"]:
        notes.append({"tone": "info", "text": "Use a paid Gemini key. Check Google's current terms on whether prompts are used to improve their products."})
    if not workspace.allow_cloud and allowed:
        notes.append({"tone": "info", "text": "Cloud models are off for the whole workspace, so the tasks marked for cloud still run locally."})
    return {"rows": rows, "notes": notes}


def preview(workspace, task, text, requested=None):
    """Where a given piece of text would go, without calling any model."""
    try:
        decision = decide(workspace, task, text, requested)
    except CloudBlocked as exc:
        return {"blocked": True, "reason": str(exc), "provider": "", "model": "", "cloud": False, "found": []}
    label = next((p["label"] for p in providers.provider_catalog()["providers"] if p["id"] == decision.provider), decision.provider)
    return {
        "blocked": False, "reason": decision.reason, "provider": label, "model": decision.model,
        "cloud": decision.cloud, "found": sensitivity(text),
    }
