"""Read-only sharing of one document with one person in another workspace."""
from django.db.models import Q
from django.utils import timezone

from .models import DocumentShare, Membership


def active_shares(member):
    """Shares this person may use right now: not revoked, not expired, and from a workspace that is not their own."""
    now = timezone.now()
    return (
        DocumentShare.objects.filter(recipient=member, revoked_at=None)
        .filter(Q(expires_at=None) | Q(expires_at__gt=now))
        .exclude(document__workspace_id=member.workspace_id)
        .select_related("document", "document__workspace", "shared_by")
    )


def shared_document_ids(member):
    return list(active_shares(member).values_list("document_id", flat=True))


def find_recipient(email, document):
    """The active account behind an email address in a different workspace, or None."""
    return (
        Membership.objects.filter(user__username__iexact=email.strip(), status=Membership.Status.ACTIVE)
        .exclude(workspace_id=document.workspace_id)
        .select_related("workspace")
        .first()
    )
