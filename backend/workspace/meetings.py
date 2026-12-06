"""Meeting requests in chat: understand the message, save the meeting, add it to Google Calendar when that is
configured (otherwise record it as simulated) and email everyone involved.

Date, time and people are read with fixed rules rather than asked of the language model, so a small local model
cannot invent a meeting. When something is missing the assistant asks for it instead of guessing.
"""
import datetime
import json
import logging
import os
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from zoneinfo import ZoneInfo

from django.core.mail import send_mail

from . import identity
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


GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
logger = logging.getLogger(__name__)
_token = {"value": "", "expires": 0.0}
_token_lock = threading.Lock()


def calendar_configured():
    """True when meetings can be added to Google Calendar."""
    if os.environ.get("DOCUTRUST_GCAL_ACCESS_TOKEN", "").strip():
        return True
    return all(os.environ.get(f"DOCUTRUST_GCAL_{key}", "").strip() for key in ("CLIENT_ID", "CLIENT_SECRET", "REFRESH_TOKEN"))


def calendar_token():
    """A Google access token, or "" when Calendar is not connected.

    DOCUTRUST_GCAL_ACCESS_TOKEN is used as given (quick tests; it expires after an hour). For lasting use, set
    DOCUTRUST_GCAL_CLIENT_ID, DOCUTRUST_GCAL_CLIENT_SECRET and DOCUTRUST_GCAL_REFRESH_TOKEN (python manage.py
    calendar_connect fetches the refresh token): a fresh access token is minted and reused until shortly before it
    expires."""
    direct = os.environ.get("DOCUTRUST_GCAL_ACCESS_TOKEN", "").strip()
    if direct:
        return direct
    client_id, secret, refresh = (os.environ.get(f"DOCUTRUST_GCAL_{key}", "").strip() for key in ("CLIENT_ID", "CLIENT_SECRET", "REFRESH_TOKEN"))
    if not (client_id and secret and refresh):
        return ""
    with _token_lock:
        if _token["value"] and time.time() < _token["expires"] - 120:
            return _token["value"]
        form = urllib.parse.urlencode({"client_id": client_id, "client_secret": secret, "refresh_token": refresh, "grant_type": "refresh_token"}).encode()
        request = urllib.request.Request(GOOGLE_TOKEN_URL, data=form, method="POST", headers={"Content-Type": "application/x-www-form-urlencoded"})
        try:
            with urllib.request.urlopen(request, timeout=20) as response:
                answer = json.loads(response.read())
        except urllib.error.HTTPError as exc:
            # 400 invalid_grant: the refresh token was revoked, or it expired (consent screen left in "Testing")
            logger.warning("Google Calendar token refresh refused (%s). Run: python manage.py calendar_connect", exc.code)
            return ""
        except (urllib.error.URLError, OSError, ValueError):
            logger.warning("Google Calendar token refresh failed: network error")
            return ""
        _token["value"] = str(answer.get("access_token", ""))
        _token["expires"] = time.time() + int(answer.get("expires_in", 3600) or 3600)
        return _token["value"]


def calendar_event(meeting):
    """Insert the event in Google Calendar when Calendar is connected. Returns (status, link, event id)."""
    token = calendar_token()
    if not token:
        return Meeting.Calendar.SIMULATED, "", ""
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
            made = json.loads(response.read())
            return Meeting.Calendar.CREATED, made.get("htmlLink", ""), made.get("id", "")
    except (urllib.error.URLError, OSError, ValueError):
        return Meeting.Calendar.SIMULATED, "", ""


def cancel_calendar_event(meeting):
    """Remove the Google Calendar event, when there is one. True when nothing is left to remove by hand."""
    token = calendar_token() if meeting.calendar_status == Meeting.Calendar.CREATED else ""
    if meeting.calendar_status != Meeting.Calendar.CREATED or not meeting.calendar_event_id or not token:
        return meeting.calendar_status != Meeting.Calendar.CREATED
    calendar = os.environ.get("DOCUTRUST_GCAL_CALENDAR_ID", "primary").strip() or "primary"
    request = urllib.request.Request(f"https://www.googleapis.com/calendar/v3/calendars/{calendar}/events/{meeting.calendar_event_id}", method="DELETE", headers={"Authorization": f"Bearer {token}"})
    try:
        urllib.request.urlopen(request, timeout=20).close()
        return True
    except (urllib.error.URLError, OSError):
        return False


def when_text(meeting):
    return meeting.starts_at.astimezone(tz()).strftime("%A %d %B %Y, %H:%M")


def send_confirmations(meeting, creator):
    recipients = [p["email"] for p in meeting.participants if p.get("email")]
    if creator.email:
        recipients.append(creator.email)
    sent = 0
    for address in dict.fromkeys(a for a in recipients if identity.deliverable(a)):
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
        meeting.calendar_status, meeting.calendar_link, meeting.calendar_event_id = calendar_event(meeting)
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


# ---------------------------------------------------------------- the room assistant
MEETING_CUE = re.compile(r"\b(meeting|meet|meets|call|sync|catch[ -]?up|stand-?up|review|demo|workshop|session|mulaqat|milte|milenge|milna)\b", re.I)
AGREE = re.compile(r"^\W*(ok(ay)?|sure|works( for me)?|sounds good|agreed?|done|confirmed?|perfect|great|yes|yep|yup|fine by me|i'?ll be there|see you then|theek hai|thik hai|ji|haan|pakka|chalega|chalo|manzoor|bilkul)\b", re.I)
CONFIRM = re.compile(r"\b(confirmed?|it'?s (settled|set|on)|we'?re (meeting|on)|let'?s (do|go with)|final|pakka|decided)\b", re.I)
TENTATIVE = re.compile(r"\b(maybe|might|perhaps|if |not sure|tentative|possibly|shayad|agar)\b", re.I)
NEGATIVE = re.compile(r"\b(can'?t|cannot|not free|busy|doesn'?t work|won'?t work|no\b|nahi|nahin|clash)", re.I)
CANCEL = re.compile(r"\b(cancel|call off|scrap|postpone|reschedule|drop)\b.{0,30}\b(meeting|call|sync|session|demo|review)\b|\b(meeting|call|sync)\b.{0,20}\b(cancel(l?ed)?|called off|postponed)\b", re.I)
LOOKBACK = 12


def decide(messages, tz_info=None):
    """Reads the latest messages of a room and says whether a meeting has been agreed.

    `messages` is a list of dicts with id, sender_id, text and at (aware datetime), oldest first, the newest being the one
    just posted. Returns None, or {"starts": datetime, "proposer_id", "agree_ids", "text"}. Rules, in order:
      1. a message with a day and a time and a meeting word is a proposal, unless it sounds tentative;
      2. it is agreed when someone else answers it with a short agreement, with nobody objecting in between;
      3. or a single message says it is confirmed (or final, pakka, decided) and names the day and time itself.
    A proposal nobody has agreed to is only a proposal.
    """
    tz_info = tz_info or tz()
    if not messages:
        return None
    latest = messages[-1]
    text = latest["text"]

    def when(msg):
        local = msg["at"].astimezone(tz_info)
        date, time = parse_date(msg["text"], local.date()), parse_time(msg["text"])
        return datetime.datetime.combine(date, time, tzinfo=tz_info) if date and time else None

    def proposes(msg):
        return bool(MEETING_CUE.search(msg["text"])) and when(msg) is not None and not TENTATIVE.search(msg["text"]) and not CANCEL.search(msg["text"])

    # 3. one message that settles it
    if proposes(latest) and CONFIRM.search(text) and "?" not in text:
        return {"starts": when(latest), "proposer_id": latest["sender_id"], "agree_ids": [], "text": text}
    # 2. an answer to an earlier proposal
    if len(text) <= 80 and AGREE.search(text) and not TENTATIVE.search(text):
        between = []
        for earlier in reversed(messages[:-1][-LOOKBACK:]):
            if proposes(earlier):
                if earlier["sender_id"] == latest["sender_id"] or any(NEGATIVE.search(m["text"]) for m in between):
                    return None
                agree = [m["sender_id"] for m in messages if m["id"] > earlier["id"] and AGREE.search(m["text"]) and m["sender_id"] != earlier["sender_id"]]
                return {"starts": when(earlier), "proposer_id": earlier["sender_id"], "agree_ids": list(dict.fromkeys(agree)), "text": earlier["text"]}
            between.append(earlier)
    return None


def _post_notice(room, text, label="Meeting assistant"):
    from .models import TeamMessage

    return TeamMessage.objects.create(room=room, sender=None, sender_label=label, content=text)


def watch_room(room, message):
    """Called after someone posts in a room that has the assistant on. Books, or cancels, a meeting when the room has decided."""
    from .models import TeamMessage
    from .policies import Actor

    from . import roomai

    if not room.meeting_assistant or message.sender_id is None:
        return None
    if roomai.wants_assistant(message):
        return roomai.answer(room, message)
    recent = list(room.messages.order_by("-id")[:LOOKBACK + 1])[::-1]
    packed = [{"id": m.pk, "sender_id": m.sender_id, "text": m.content, "at": m.created_at} for m in recent]
    now = timezone.now()
    # A model reads the room when one is available; otherwise the fixed rules below do
    read = roomai.read_meeting(room, message)
    cancelling = read["action"] == "cancel" if read else bool(CANCEL.search(message.content))

    if cancelling:
        meeting = Meeting.objects.filter(room=room, cancelled_at=None, starts_at__gt=now).order_by("-created_at").first()
        if meeting is None:
            return None
        removed = cancel_calendar_event(meeting)
        meeting.cancelled_at = now
        meeting.save(update_fields=["cancelled_at"])
        append_audit(Actor(message.sender), "meeting.cancel", "meeting", meeting.pk, {"room": room.name, "title": meeting.title})
        for address in dict.fromkeys(p["email"] for p in meeting.participants if identity.deliverable(p.get("email"))):
            send_mail(f"Cancelled: {meeting.title}", f"The meeting {meeting.title} on {when_text(meeting)} was cancelled.", None, [address], fail_silently=True)
        return _post_notice(room, f"Meeting cancelled: {meeting.title}, {when_text(meeting)}. Cancellation emails were sent." + ("" if removed else " The calendar event could not be removed automatically; please delete it by hand."))

    decision = (read.get("decision") if read["action"] == "book" else None) if read else decide(packed)
    if decision is None or decision["starts"] <= now:
        return None
    if Meeting.objects.filter(room=room, starts_at=decision["starts"], cancelled_at=None).exists():
        return None
    by_id = {m.pk: m for m in Membership.objects.filter(pk__in=[decision["proposer_id"], *decision["agree_ids"]], status="active")}
    proposer = by_id.get(decision["proposer_id"]) or message.sender
    people = {pid: {"name": m.display_name, "email": m.email} for pid, m in by_id.items()}
    for named in people_in(decision["text"], room.workspace_id, proposer):
        people.setdefault(named["email"] or named["name"], named)
    participants = list(people.values())
    meeting = Meeting(workspace_id=room.workspace_id, created_by=proposer, room=room, source="room", title=decision.get("title") or (make_title(decision["text"], []) if make_title(decision["text"], []) != "Meeting" else f"Meeting in {room.name}"),
                      starts_at=decision["starts"], participants=participants, reason=f"Agreed in the room {room.name}")
    meeting.calendar_status, meeting.calendar_link, meeting.calendar_event_id = calendar_event(meeting)
    meeting.save()
    sent = send_confirmations(meeting, proposer)
    append_audit(Actor(proposer), "meeting.auto_create", "meeting", meeting.pk, {"room": room.name, "calendar": meeting.calendar_status, "participants": len(participants)})
    where = "added to Google Calendar" if meeting.calendar_status == Meeting.Calendar.CREATED else "recorded here (Google Calendar is not connected)"
    names = ", ".join(p["name"] for p in participants)
    return _post_notice(room, f"Meeting scheduled: {meeting.title}\nWhen: {when_text(meeting)}\nWith: {names}\nCalendar: {where}\nConfirmation emails sent: {sent}\nSay \"cancel the meeting\" here to cancel it.")
