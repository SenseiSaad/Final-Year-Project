"""Per-workspace usage and limits. Defaults come from the environment, a workspace may carry its own override."""
from datetime import timedelta

from django.db.models import Count, Q, Sum
from django.db.models.functions import TruncDate
from django.utils import timezone

from .models import AIMessage, DocumentChunk, Membership, WorkspaceDocument

MB = 1024 * 1024


class LimitReached(Exception):
    """A workspace limit stops the action. The message is written for the person who hit it."""


def limit(workspace, key):
    """The workspace's own override, an environment override, or its plan's limit (see ``plans``)."""
    from . import plans

    return plans.limit(workspace, key)


def _start_of_today():
    now = timezone.localtime()
    return now.replace(hour=0, minute=0, second=0, microsecond=0)


def questions_today(workspace_id):
    return AIMessage.objects.filter(thread__workspace_id=workspace_id, kind="user", created_at__gte=_start_of_today()).count()


def storage_bytes(workspace_id):
    return WorkspaceDocument.objects.filter(workspace_id=workspace_id).aggregate(n=Sum("size_bytes"))["n"] or 0


def check_upload(workspace, new_bytes, replacing=False, new_document=True, owner=None):
    docs = WorkspaceDocument.objects.filter(workspace_id=workspace.pk).count()
    if new_document and owner is not None:
        # The proposal's per-person cap, so one member cannot fill the whole workspace
        own = WorkspaceDocument.objects.filter(workspace_id=workspace.pk, owner=owner).count()
        if own >= limit(workspace, "documents_per_member"):
            raise LimitReached(f"You have reached your limit of {limit(workspace, 'documents_per_member')} documents. Delete one of yours first.")
    if new_document and docs >= limit(workspace, "documents"):
        raise LimitReached(f"This workspace has reached its limit of {limit(workspace, 'documents')} documents. Delete one first.")
    cap = limit(workspace, "storage_mb") * MB
    if storage_bytes(workspace.pk) + new_bytes > cap:
        raise LimitReached(f"This file would take the workspace over its {limit(workspace, 'storage_mb')} MB storage limit.")


def check_question(workspace):
    cap = limit(workspace, "questions_per_day")
    if questions_today(workspace.pk) >= cap:
        raise LimitReached(f"This workspace has used its {cap} questions for today. The count resets at midnight UTC.")


def summary(workspace, days=14):
    from . import plans

    wid = workspace.pk
    today = timezone.localdate()
    first = today - timedelta(days=days - 1)
    since = timezone.now() - timedelta(days=30)
    messages = AIMessage.objects.filter(thread__workspace_id=wid)

    per_day = {
        row["day"]: row
        for row in messages.filter(created_at__date__gte=first)
        .annotate(day=TruncDate("created_at"))
        .values("day")
        .annotate(
            questions=Count("pk", filter=Q(kind="user")),
            refused=Count("pk", filter=Q(kind="assistant", status="refused")),
        )
    }
    daily = [
        {"date": (first + timedelta(days=i)).isoformat(),
         "questions": per_day.get(first + timedelta(days=i), {}).get("questions", 0),
         "refused": per_day.get(first + timedelta(days=i), {}).get("refused", 0)}
        for i in range(days)
    ]

    answers = messages.filter(kind="assistant", created_at__gte=since)
    answered, refused = answers.filter(status="answered").count(), answers.filter(status="refused").count()
    members = list(
        messages.filter(kind="user", created_at__gte=since)
        .values("thread__owner_id", "thread__owner__display_name")
        .annotate(questions=Count("pk"))
        .order_by("-questions")[:10]
    )
    times = sorted(answers.exclude(response_ms=None).values_list("response_ms", flat=True))
    firsts = sorted(answers.exclude(first_token_ms=None).values_list("first_token_ms", flat=True))
    rated = answers.exclude(rating=None)
    helpful, unhelpful = rated.filter(rating=1).count(), rated.filter(rating=-1).count()
    docs = WorkspaceDocument.objects.filter(workspace_id=wid)
    used_storage = storage_bytes(wid)
    return {
        "plan": plans.describe(workspace),
        "limits": {
            "members": {"used": Membership.objects.filter(workspace_id=wid, status="active").count(), "limit": limit(workspace, "members")},
            "documents": {"used": docs.count(), "limit": limit(workspace, "documents")},
            "storage_bytes": {"used": used_storage, "limit": limit(workspace, "storage_mb") * MB},
            "questions_today": {"used": questions_today(wid), "limit": limit(workspace, "questions_per_day")},
        },
        "totals": {
            "members": Membership.objects.filter(workspace_id=wid, status="active").count(),
            "documents": docs.count(),
            "passages": DocumentChunk.objects.filter(document__workspace_id=wid).count(),
            "questions_30d": messages.filter(kind="user", created_at__gte=since).count(),
            "answered_30d": answered,
            "refused_30d": refused,
            "refusal_rate": round(refused / (answered + refused), 3) if answered + refused else None,
            "active_askers_30d": len(members),
            "response_ms": {
                "samples": len(times),
                "average": round(sum(times) / len(times)) if times else None,
                "median": times[len(times) // 2] if times else None,
                "p95": times[min(len(times) - 1, int(len(times) * 0.95))] if times else None,
            },
            "first_token_ms": {"samples": len(firsts), "median": firsts[len(firsts) // 2] if firsts else None},
            "ratings": {"helpful": helpful, "not_helpful": unhelpful, "unrated": answers.count() - helpful - unhelpful},
        },
        "daily": daily,
        "top_askers": [{"id": m["thread__owner_id"], "name": m["thread__owner__display_name"], "questions": m["questions"]} for m in members],
    }


def check_members(workspace, adding=1):
    active = Membership.objects.filter(workspace_id=workspace.pk, status="active").count()
    cap = limit(workspace, "members")
    if active + adding > cap:
        raise LimitReached(f"This workspace's plan allows {cap} people. Remove someone or move to a larger plan first.")
