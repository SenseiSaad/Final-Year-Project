"""Who is calling, and the permission-first access rules.

Every query starts from the caller's workspace; the document and room rules apply after that.
"""

from dataclasses import dataclass

from django.db.models import Count

from .models import Membership, Department, WorkspaceDocument


class Unauthenticated(Exception):
    pass


@dataclass(frozen=True)
class Actor:
    persona: Membership

    @property
    def workspace_id(self):
        return self.persona.workspace_id

    @property
    def role(self):
        return self.persona.role

    @property
    def department(self):
        return self.persona.department

    @property
    def label(self):
        return self.persona.display_name

    def can(self, permission):
        return self.role.has_permission(permission)


def resolve_actor(request):
    """The active member behind the access cookie (or Bearer token). Raises Unauthenticated."""
    from . import authn

    raw = request.COOKIES.get(authn.ACCESS_COOKIE)
    header = request.headers.get("Authorization", "")
    if not raw and header.startswith("Bearer "):
        raw = header[7:].strip()
    user = authn.user_from_access(raw) if raw else None
    persona = (
        Membership.objects.select_related("role", "department", "workspace")
        .filter(user=user, status=Membership.Status.ACTIVE).first()
        if user else None
    )
    if persona is None:
        raise Unauthenticated("Sign in to continue.")
    if request.method not in ("GET", "HEAD", "OPTIONS") and not request.headers.get("Authorization"):
        if request.headers.get(authn.CSRF_HEADER) != authn.CSRF_VALUE:
            raise Unauthenticated("Missing request header.")
    return Actor(persona)


def department_children_map(workspace_id):
    children = {}
    for dept_id, parent_id in Department.objects.filter(workspace_id=workspace_id).values_list("id", "parent_id"):
        children.setdefault(parent_id, []).append(dept_id)
    return children


def with_descendants(department_ids, workspace_id):
    children = department_children_map(workspace_id)
    found = set(department_ids)
    pending = list(found)
    while pending:
        for child in children.get(pending.pop(), []):
            if child not in found:
                found.add(child)
                pending.append(child)
    return found


def subordinate_ids(persona):
    """Everyone who reports to ``persona`` directly or through other reports."""
    from .hierarchy import subordinate_ids as below

    return below(persona)


class AccessScope:
    """Everything needed to evaluate the access rules without per-row queries."""

    def __init__(self, actor):
        self.actor = actor
        persona = actor.persona
        self.persona_id = persona.pk
        self.role_id = persona.role_id
        self.department_id = persona.department_id
        self.view_all_documents = actor.can("documents.view_all")
        self.view_all_rooms = actor.can("rooms.view_all")
        self.managed_ids = with_descendants(
            persona.managed_departments.values_list("id", flat=True), persona.workspace_id
        )
        self.subordinates = subordinate_ids(persona)

    def can_access_document(self, document):
        """Owner, explicit grants and role policy; department membership never crosses departments."""
        if self.view_all_documents or document.owner_id == self.persona_id:
            return True
        if any(p.pk == self.persona_id for p in document.persona_grants.all()):
            return True
        if any(r.pk == self.role_id for r in document.role_grants.all()):
            return True
        if self.department_id and any(d.pk == self.department_id for d in document.department_grants.all()):
            return True
        if document.access_mode == WorkspaceDocument.AccessMode.SCOPE:
            return False
        if document.department_id is None:
            return True  # Company-wide under the role-based policy.
        if document.department_id == self.department_id:
            return True
        if document.department_id in self.managed_ids:
            return True
        return document.owner_id in self.subordinates

    def can_access_room(self, room):
        if self.view_all_rooms or room.is_general or room.scope == "workspace":
            return True
        if room.created_by_id == self.persona_id:
            return True
        if room.scope == "department":
            return room.department_id in ({self.department_id} | self.managed_ids)
        return any(m.pk == self.persona_id for m in room.members.all())


def document_queryset(actor):
    return (
        WorkspaceDocument.objects.filter(workspace_id=actor.workspace_id).select_related("department", "owner")
        .prefetch_related("role_grants", "department_grants", "persona_grants")
        .annotate(chunk_count=Count("chunks"))
    )


def accessible_documents(actor, scope=None):
    scope = scope or AccessScope(actor)
    return [doc for doc in document_queryset(actor) if scope.can_access_document(doc)]


def can_assign_permissions(actor, permissions):
    """Nobody can hand out permissions they do not hold themselves."""
    if actor.can("*"):
        return True
    held = set(actor.role.permissions or [])
    return "*" not in permissions and set(permissions) <= held
