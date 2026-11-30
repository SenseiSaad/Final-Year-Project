"""Meeting requests in chat: understand the message, save the meeting, add it to Google Calendar when that is
configured (otherwise record it as simulated) and email everyone involved.

Date, time and people are read with fixed rules rather than asked of the language model, so a small local model
cannot invent a meeting. When something is missing the assistant asks for it instead of guessing.
"""
import datetime
import json
import os
import re
import urllib.error
import urllib.request
from zoneinfo import ZoneInfo

from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone

from .audit import append_audit
from .models import AIMessage, Meeting, Membership

SCHEDULE_CUES = r"\b(schedule|set up|setup|arrange|book|fix|organi[sz]e|plan|rakh|rakho|rakhni|karni|karna|set)\b"
WEEKDAYS = {"monday": 0, "tuesday": 1, "wednesday": 2, "thursday": 3, "friday": 4, "saturday": 5, "sunday": 6,
            "somwar": 0, "peer": 0, "mangal": 1, "budh": 2, "jumerat": 3, "jumah": 4, "juma": 4, "hafta": 5, "itwar": 6}
EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")


def tz():
    try:
        return ZoneInfo(os.environ.get("DOCUTRUST_MEETING_TZ", "Asia/Karachi"))
    except Exception:
        return ZoneInfo("UTC")


def detect(question):
    """True when a chat message asks for a meeting to be set up (not a question about meetings)."""
    q = question.lower()
    return bool(re.search(r"\b(meeting|meet|mulaqat|call)\b", q) and re.search(SCHEDULE_CUES, q) and not re.match(r"\s*(what|when|why|how|who|where|is|are|does|do|can you explain)\b", q))


def parse_date(text, today):
    q = text.lower()
    if m := re.search(r"\b(\d{4})-(\d{2})-(\d{2})\b", q):
        try:
            return datetime.date(int(m[1]), int(m[2]), int(m[3]))
        except ValueError:
            return None
    if re.search(r"\b(day after tomorrow|parso)\b", q):
        return today + datetime.timedelta(days=2)
    if re.search(r"\b(tomorrow|kal)\b", q):
        return today + datetime.timedelta(days=1)
    if re.search(r"\b(today|aaj)\b", q):
        return today
    for name, index in WEEKDAYS.items():
        if re.search(rf"\b{name}\b", q):
            ahead = (index - today.weekday()) % 7 or 7
            return today + datetime.timedelta(days=ahead)
    months = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"]
    for i, name in enumerate(months, start=1):
        if m := re.search(rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s+{name}\b|\b{name}\s+(\d{{1,2}})(?:st|nd|rd|th)?\b", q):
            day = int(m[1] or m[2])
            try:
                date = datetime.date(today.year, i, day)
            except ValueError:
                return None
            return date if date >= today else date.replace(year=today.year + 1)
    return None


def parse_time(text):
    q = text.lower()
    if m := re.search(r"\b(\d{1,2})[:.](\d{2})\s*(am|pm)?\b", q):
        h, minute, half = int(m[1]), int(m[2]), m[3]
    elif m := re.search(r"\b(\d{1,2})\s*(am|pm)\b", q):
        h, minute, half = int(m[1]), 0, m[2]
    elif m := re.search(r"\b(?:at|ko|baje|@)\s*(\d{1,2})\b|\b(\d{1,2})\s*baje\b", q):
        h, minute, half = int(m[1] or m[2]), 0, None
        if half is None and 1 <= h <= 6:
            half = "pm"  # "3 baje" in an office day means the afternoon
    else:
        return None
    if half == "pm" and h < 12:
        h += 12
    if half == "am" and h == 12:
        h = 0
    return datetime.time(h, minute) if 0 <= h < 24 and 0 <= minute < 60 else None


def people_in(text, workspace_id, creator):
    """Members named in the message (by first name, full name or email) plus any plain email addresses."""
    found, lowered = {}, text.lower()
    for member in Membership.objects.filter(workspace_id=workspace_id, status="active").exclude(pk=creator.pk):
        names = {member.display_name.lower(), member.display_name.split()[0].lower() if member.display_name else "", member.username.lower()}
        if member.email and member.email.lower() in lowered or any(n and re.search(rf"\b{re.escape(n)}\b", lowered) for n in names):
            found[member.email or member.display_name] = {"name": member.display_name, "email": member.email}
    for address in EMAIL_RE.findall(text):
        found.setdefault(address.lower(), {"name": address, "email": address.lower()})
    return list(found.values())


def make_title(question, people):
    m = re.search(r"(?:about|regarding|for|on)\s+(?:the\s+)?([a-z0-9 ,&-]{3,60}?)(?=\s+(?:tomorrow|today|kal|aaj|at|on|with|next)\b|[.,]|$)", question, re.I)
    if m and not parse_date(m[1], datetime.date.today()):
        return m[1].strip().capitalize()
    return f"Meeting with {', '.join(p['name'] for p in people)}" if people else "Meeting"


def calendar_event(meeting):
    """Insert the event in Google Calendar when an access token is configured. Returns (status, link)."""
    token = os.environ.get("DOCUTRUST_GCAL_ACCESS_TOKEN", "").strip()
    if not token:
        return Meeting.Calendar.SIMULATED, ""
    calendar = os.environ.get("DOCUTRUST_GCAL_CALENDAR_ID", "primary").strip() or "primary"
    body = {
        "summary": meeting.title,
        "description": meeting.reason,
        "start": {"dateTime": meeting.starts_at.isoformat()},
        "end": {"dateTime": (meeting.starts_at + datetime.timedelta(minutes=meeting.duration_min)).isoformat()},
        "attendees": [{"email": p["email"]} for p in meeting.participants if p.get("email")],
    }
    request = urllib.request.Request(
        f"https://www.googleapis.com/calendar/v3/calendars/{calendar}/events",
        data=json.dumps(body).encode(), method="POST",
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            return Meeting.Calendar.CREATED, json.loads(response.read()).get("htmlLink", "")
    except (urllib.error.URLError, OSError, ValueError):
        return Meeting.Calendar.SIMULATED, ""


def when_text(meeting):
    return meeting.starts_at.astimezone(tz()).strftime("%A %d %B %Y, %H:%M")


def send_confirmations(meeting, creator):
    recipients = [p["email"] for p in meeting.participants if p.get("email")]
    if creator.email:
        recipients.append(creator.email)
    sent = 0
    for address in dict.fromkeys(recipients):
        sent += send_mail(
            f"Meeting: {meeting.title}",
            f"{meeting.title}\n{when_text(meeting)}\nOrganised by {creator.display_name}.\n" + (f"\n{meeting.reason}\n" if meeting.reason else ""),
            None, [address], fail_silently=True,
        )
    return sent


def handle_in_thread(actor, thread, question):
    """Turn a meeting request into a saved meeting and a reply. Returns (user_message, reply)."""
    now = timezone.now().astimezone(tz())
    date, time = parse_date(question, now.date()), parse_time(question)
    people = people_in(question, actor.workspace_id, actor.persona)
    problems = []
    if date is None:
        problems.append("the day")
    if time is None:
        problems.append("the time")
    meeting = None
    if problems:
        text = f"I can set that meeting up. Tell me {' and '.join(problems)}, for example \"tomorrow at 3pm\"."
    elif datetime.datetime.combine(date, time, tzinfo=tz()) < now:
        text = "That time has already passed. Give me a day and time in the future."
    else:
        starts = datetime.datetime.combine(date, time, tzinfo=tz())
        meeting = Meeting(workspace_id=actor.workspace_id, created_by=actor.persona, title=make_title(question, people)[:160],
                          starts_at=starts, participants=people, reason=question[:500])
        meeting.calendar_status, meeting.calendar_link = calendar_event(meeting)
    with transaction.atomic():
        if meeting:
            meeting.save()
        first = not thread.messages.exists()
        user_message = AIMessage.objects.create(thread=thread, kind=AIMessage.Kind.USER, content=question)
        if meeting:
            sent = send_confirmations(meeting, actor.persona)
            names = ", ".join(p["name"] for p in people) or "just you"
            where = "added to Google Calendar" if meeting.calendar_status == Meeting.Calendar.CREATED else "recorded here (Google Calendar is not connected, so no calendar event was made)"
            text = f"Meeting scheduled: {meeting.title}\nWhen: {when_text(meeting)}\nWith: {names}\nCalendar: {where}\nEmail confirmations sent: {sent}"
            append_audit(actor, "meeting.create", "meeting", meeting.pk, {"title": meeting.title, "calendar": meeting.calendar_status, "participants": len(people)})
        reply = AIMessage.objects.create(thread=thread, kind=AIMessage.Kind.ASSISTANT, content=text, status=AIMessage.Status.ANSWERED, draft_title="")
        if first:
            thread.title = " ".join(question.split())[:80]
        thread.save()
    return user_message, reply
