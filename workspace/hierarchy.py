"""Who can see whom: a person sees themselves and everyone below them in the reporting line.

Nobody sees a person at their own level or above, whatever their permissions, except
the Admin role (the wildcard permission), which has full control by design.
"""

from .models import Membership


def subordinate_ids(persona):
    """Everyone below ``persona`` in the reporting line (direct and indirect)."""
    children = {}
    for pk, boss in Membership.objects.filter(workspace_id=persona.workspace_id, status="active").values_list("pk", "reports_to_id"):
        children.setdefault(boss, []).append(pk)
    found, queue = set(), list(children.get(persona.pk, []))
    while queue:
        pk = queue.pop()
        if pk in found or pk == persona.pk:
            continue
        found.add(pk)
        queue.extend(children.get(pk, []))
    return found


def is_full_access(actor):
    return actor.role.has_permission("*")


def visible_member_ids(actor):
    """Ids of members whose people-level records (attendance, timeline) the actor may open."""
    if is_full_access(actor):
        return set(Membership.objects.filter(workspace_id=actor.persona.workspace_id).values_list("pk", flat=True))
    return {actor.persona.pk} | subordinate_ids(actor.persona)


def can_view_member(actor, member):
    return member.pk in visible_member_ids(actor)
