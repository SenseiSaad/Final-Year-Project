"""Creating workspaces and their built-in roles."""

from django.db import transaction
from django.utils.text import slugify

from .audit import append_audit
from .models import Membership, TeamRoom, Workspace, WorkspaceRole
from .permissions import OWNER, ROLE_DEFS


def ensure_system_roles(workspace):
    roles = {}
    for code, (name, rank, description, permissions) in ROLE_DEFS.items():
        roles[code], _ = WorkspaceRole.objects.get_or_create(
            workspace=workspace, code=code,
            defaults={"name": name, "rank": rank, "description": description,
                      "permissions": permissions, "is_system": True},
        )
    return roles


def unique_username(workspace, base):
    base = slugify(base)[:60] or "member"
    name, n = base, 1
    while Membership.objects.filter(workspace=workspace, username=name).exists():
        n += 1
        name = f"{base}-{n}"
    return name


@transaction.atomic
def create_workspace(name, owner_user, owner_name, protected=False, *, kind="organization", website="", expected_size=None, designation="", slug=None, handle=None):
    """A new workspace with its roles, a General room and the signer as its single Owner."""
    workspace = Workspace.objects.create(name=name.strip()[:120], is_protected=protected, kind=kind, website=website, expected_size=expected_size, slug=slug if kind == "organization" else None)
    roles = ensure_system_roles(workspace)
    owner = Membership.objects.create(
        workspace=workspace, user=owner_user, role=roles[OWNER],
        display_name=owner_name.strip()[:120] or owner_user.email, email=owner_user.email,
        designation=designation.strip()[:120],
        username=unique_username(workspace, handle or owner_user.email.split("@")[0]),
    )
    TeamRoom.objects.create(
        workspace=workspace, name="General", is_general=True, scope="workspace",
        description="Workspace-wide room for announcements and questions.",
    )
    from .policies import Actor

    append_audit(Actor(owner), "workspace.create", "workspace", workspace.pk, {"name": workspace.name, "kind": kind})
    return workspace, owner


def purge_workspace(workspace):
    """Delete a workspace with everything in it, including its accounts. Protected workspaces are refused."""
    if workspace.is_protected:
        raise ValueError("A protected workspace cannot be deleted.")
    from django.contrib.auth import get_user_model

    from .models import Department, Invite, TeamRoom, WorkspaceDocument

    user_ids = list(Membership.objects.filter(workspace=workspace).values_list("user_id", flat=True))
    from .models import DocumentVersion

    for old in DocumentVersion.objects.filter(document__workspace=workspace):
        if old.file:
            old.file.delete(save=False)
    for doc in WorkspaceDocument.objects.filter(workspace=workspace):
        if doc.file:
            doc.file.delete(save=False)
    WorkspaceDocument.objects.filter(workspace=workspace).delete()
    TeamRoom.objects.filter(workspace=workspace).delete()
    Invite.objects.filter(workspace=workspace).delete()
    Membership.objects.filter(workspace=workspace).update(reports_to=None)
    Membership.objects.filter(workspace=workspace).delete()
    Department.objects.filter(workspace=workspace).update(parent=None)
    Department.objects.filter(workspace=workspace).delete()
    workspace.delete()
    get_user_model().objects.filter(pk__in=user_ids).delete()
