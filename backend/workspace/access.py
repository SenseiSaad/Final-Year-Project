"""Who may grant, invite, change or deactivate whom. Rank decides; permissions unlock."""

from .hierarchy import subordinate_ids
from .models import Department
from .permissions import OWNER
from .policies import with_descendants


def managed_department_ids(actor):
    return with_descendants(actor.persona.managed_departments.values_list("id", flat=True), actor.workspace_id)


def can_assign_role(actor, role):
    """Same workspace, never the Owner role, and strictly below the actor's own rank."""
    return role.workspace_id == actor.workspace_id and role.code != OWNER and role.rank < actor.role.rank


def can_manage_member(actor, target):
    """The actor outranks the target, and is either a full user manager or the target is on their team."""
    if target.workspace_id != actor.workspace_id or target.pk == actor.persona.pk:
        return False
    if target.role.code == OWNER or target.role.rank >= actor.role.rank:
        return False
    if actor.can("users.manage"):
        return True
    if actor.can("users.manage_scoped"):
        return target.department_id in managed_department_ids(actor) or target.pk in subordinate_ids(actor.persona)
    return False


def can_invite_into(actor, department):
    if actor.can("users.invite"):
        return True
    if actor.can("users.invite_scoped"):
        return department is not None and department.pk in managed_department_ids(actor)
    return False


def can_place_in(actor, department):
    """Moving someone into a department: full managers anywhere, scoped managers inside their own."""
    if actor.can("users.manage"):
        return True
    return department is not None and department.pk in managed_department_ids(actor)


def workspace_department(actor, pk):
    if pk in (None, "", "null"):
        return None
    try:
        return Department.objects.get(pk=int(pk), workspace_id=actor.workspace_id)
    except (Department.DoesNotExist, TypeError, ValueError):
        return False
