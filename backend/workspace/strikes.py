"""Absences, strikes and account freezing. Absences are business days (Monday to Friday) without a check-in."""
import calendar
import datetime

from django.db import transaction
from django.utils import timezone

from .audit import append_audit
from .models import AttendanceEvaluation, AttendanceRecord, Membership

ABSENCES_PER_STRIKE = 3
STRIKES_TO_FREEZE = 3
OWNER_RANK = 100


def month_bounds(month):
    year, number = map(int, month.split("-"))
    first = datetime.date(year, number, 1)
    return first, first.replace(day=calendar.monthrange(year, number)[1])


def business_days(start, end):
    days, day = [], start
    while day <= end:
        if day.weekday() < 5:
            days.append(day)
        day += datetime.timedelta(days=1)
    return days


def absent_days(member, month, today=None):
    """Business days in the month, from the day the person joined up to yesterday (today is still open), with no check-in."""
    today = today or timezone.localdate()
    first, last = month_bounds(month)
    start = max(first, member.created_at.date())
    end = min(last, today - datetime.timedelta(days=1))
    if end < start:
        return []
    present = set(AttendanceRecord.objects.filter(member=member, day__range=(start, end)).values_list("day", flat=True))
    return [d for d in business_days(start, end) if d not in present]


def evaluate_month(actor, month, today=None):
    """Add a strike to everyone with three or more absences in the month, and freeze at three strikes.

    Safe to run again: a member already evaluated for the month is reported, not penalised twice. Owners are
    counted but never struck, because the Owner account can never be frozen.
    """
    from . import authn

    results = []
    for member in Membership.objects.filter(workspace_id=actor.workspace_id, status=Membership.Status.ACTIVE).select_related("role"):
        previous = AttendanceEvaluation.objects.filter(member=member, month=month).first()
        if previous:
            results.append({"id": member.pk, "name": member.display_name, "absences": previous.absences, "strikes": member.strikes,
                            "strike_added": previous.strike_added, "frozen": previous.froze_account, "already_done": True})
            continue
        absences = len(absent_days(member, month, today))
        strike = absences >= ABSENCES_PER_STRIKE and member.role.rank < OWNER_RANK
        froze = False
        with transaction.atomic():
            if strike:
                member.strikes += 1
                if member.strikes >= STRIKES_TO_FREEZE:
                    member.status = Membership.Status.FROZEN
                    froze = True
                member.save(update_fields=["strikes", "status"])
            AttendanceEvaluation.objects.create(member=member, month=month, absences=absences, strike_added=strike, froze_account=froze)
            if strike:
                append_audit(actor, "attendance.strike", "member", member.pk, {"month": month, "absences": absences, "strikes": member.strikes})
            if froze:
                append_audit(actor, "member.freeze", "member", member.pk, {"reason": f"{member.strikes} strikes"})
        if froze:
            authn.revoke_user_sessions(member.user)
        results.append({"id": member.pk, "name": member.display_name, "absences": absences, "strikes": member.strikes,
                        "strike_added": strike, "frozen": froze, "already_done": False})
    append_audit(actor, "attendance.evaluate", "attendance", month, {"members": len(results), "strikes": sum(r["strike_added"] for r in results)})
    return results
