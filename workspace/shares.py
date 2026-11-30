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


def find_recipient_by_code(code, email, document):
    """The person who receives a share addressed to a company code: the named person if an email is given and they belong
    to that company, otherwise that company's Owner. None when the code, the person or the Owner does not exist."""
    people = Membership.objects.filter(workspace__company_code=code, status=Membership.Status.ACTIVE).exclude(workspace_id=document.workspace_id).select_related("workspace")
    if email:
        return people.filter(user__username__iexact=email).first()
    return people.filter(role__code="owner").first()
