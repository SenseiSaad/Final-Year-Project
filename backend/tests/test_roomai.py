"""Gemini reading a room: what it may book, and what it may not."""
import datetime
from types import SimpleNamespace

import pytest

from workspace import meetings, providers, roomai, router

TZ = meetings.tz()
BASE = datetime.datetime(2026, 11, 30, 9, 0, tzinfo=TZ)  # a Monday


def msg(pk, sender, text, minutes=0):
    return SimpleNamespace(pk=pk, sender_id=sender, sender=SimpleNamespace(pk=sender), sender_label=f"P{sender}", content=text, created_at=BASE + datetime.timedelta(minutes=pk + minutes))


class Rows(list):
    def filter(self, **kw):
        return Rows(m for m in self if m.pk <= kw["pk__lte"])

    def order_by(self, _key):
        return Rows(sorted(self, key=lambda m: -m.pk))


def room(*rows):
    return SimpleNamespace(workspace=SimpleNamespace(), name="Ops", messages=Rows(rows))


GEMINI = router.Decision("gemini", "gemini-test", True, "Beta")


@pytest.fixture
def model(monkeypatch):
    """Control what the model says; record whether it was asked."""
    state = {"reply": '{"action": "none"}', "asked": 0, "decision": GEMINI}
    monkeypatch.setattr(router, "decide", lambda *a, **k: state["decision"])

    def run(actor, task, system, prompt, **k):
        state["asked"] += 1
        state["prompt"] = prompt
        if isinstance(state["reply"], Exception):
            raise state["reply"]
        return state["reply"], state["decision"]

    monkeypatch.setattr(router, "run", run)
    return state


def test_a_proposal_with_an_agreement_is_booked(model):
    rows = (msg(1, 1, "Can we meet Friday at 3pm about the budget?"), msg(2, 2, "Works for me"))
    model["reply"] = '```json\n{"action": "book", "starts": "2026-12-04 15:00", "proposal_id": 1, "agree_ids": [2], "title": "Budget review"}\n```'
    read = roomai.read_meeting(room(*rows), rows[-1])
    assert read["action"] == "book"
    d = read["decision"]
    assert d["starts"] == datetime.datetime(2026, 12, 4, 15, 0, tzinfo=TZ)
    assert (d["proposer_id"], d["agree_ids"], d["title"]) == (1, [2], "Budget review")


def test_the_prompt_carries_the_messages_and_today(model):
    rows = (msg(1, 1, "Meet Friday at 3pm?"), msg(2, 2, "ok"))
    roomai.read_meeting(room(*rows), rows[-1])
    assert "[1] P1: Meet Friday at 3pm?" in model["prompt"] and "Newest message id: 2" in model["prompt"]


def test_an_invented_message_id_books_nothing(model):
    rows = (msg(1, 1, "Meet Friday at 3pm?"), msg(2, 2, "ok"))
    model["reply"] = '{"action": "book", "starts": "2026-12-04 15:00", "proposal_id": 99, "agree_ids": [2]}'
    assert roomai.read_meeting(room(*rows), rows[-1])["action"] == "none"


def test_a_bad_time_books_nothing(model):
    rows = (msg(1, 1, "Meet Friday at 3pm?"), msg(2, 2, "ok"))
    model["reply"] = '{"action": "book", "starts": "next friday afternoon", "proposal_id": 1, "agree_ids": [2]}'
    assert roomai.read_meeting(room(*rows), rows[-1])["action"] == "none"


def test_a_proposal_nobody_answered_books_nothing(model):
    rows = (msg(1, 1, "Meet Friday at 3pm?"), msg(2, 1, "anyone?"))
    model["reply"] = '{"action": "book", "starts": "2026-12-04 15:00", "proposal_id": 1, "agree_ids": [1]}'
    assert roomai.read_meeting(room(*rows), rows[-1])["action"] == "none"


def test_a_cancel_is_passed_on(model):
    rows = (msg(1, 1, "Please cancel Friday's meeting"),)
    model["reply"] = '{"action": "cancel"}'
    assert roomai.read_meeting(room(*rows), rows[-1])["action"] == "cancel"


@pytest.mark.parametrize("reply", ["sorry I cannot", "{not json", providers.ProviderFailure("down")])
def test_an_unusable_answer_hands_over_to_the_fixed_rules(model, reply):
    rows = (msg(1, 1, "Meet Friday at 3pm?"), msg(2, 2, "ok"))
    model["reply"] = reply
    assert roomai.read_meeting(room(*rows), rows[-1]) is None


def test_a_local_model_never_books(model):
    model["decision"] = router.Decision("local", "tiny", False, "private")
    rows = (msg(1, 1, "Meet Friday at 3pm?"), msg(2, 2, "ok"))
    assert roomai.read_meeting(room(*rows), rows[-1]) is None
    assert model["asked"] == 0


def test_small_talk_does_not_call_the_model(model):
    rows = (msg(1, 1, "Lunch was great"), msg(2, 2, "ok sounds good"), msg(3, 1, "thanks everyone"))
    for i in range(1, 4):
        assert roomai.read_meeting(room(*rows[:i]), rows[i - 1])["action"] == "none"
    assert model["asked"] == 0


def test_a_short_agreement_after_a_proposal_does_call_the_model(model):
    rows = (msg(1, 1, "Meet Friday at 3pm?"), msg(2, 2, "ok"))
    roomai.read_meeting(room(*rows), rows[-1])
    assert model["asked"] == 1


def test_mentions_are_recognised():
    assert roomai.wants_assistant(msg(1, 1, "@assistant summarise this"))
    assert roomai.wants_assistant(msg(1, 1, "hey @AI what did we decide?"))
    assert not roomai.wants_assistant(msg(1, 1, "email me at bob@assistant.com"))
    assert not roomai.wants_assistant(msg(1, 1, "the assistant manager said no"))


@pytest.mark.parametrize("text", ["@ai summarise", "@AI summarise", "@docutrust_ai what next?", "@docutrust what next?", "@DocuTrust-AI hi", "@docutrustai hi", "@assistant hi", "hey @bot hi", "thanks @ai."])
def test_every_way_of_calling_the_assistant_works(text):
    assert roomai.wants_assistant(msg(1, 1, text))


@pytest.mark.parametrize("text", ["write to bob@ai.com", "@aiden can you check?", "@docutrust_ai_team please", "email @ai.example"])
def test_names_that_only_start_like_it_do_not(text):
    assert not roomai.wants_assistant(msg(1, 1, text))


@pytest.mark.parametrize("text", ["take notes of this", "make notes from the discussion", "note this down", "save a note of the call", "write the minutes", "notes bana do"])
def test_note_requests_are_recognised(text):
    assert roomai.NOTE_INTENT.search(text)


@pytest.mark.parametrize("text", ["what is the leave policy?", "summarise the thread", "any note-worthy points?"])
def test_questions_are_not_note_requests(text):
    assert not roomai.NOTE_INTENT.search(text)


def test_the_assistant_replies_in_the_room(model, monkeypatch):
    posted = []
    monkeypatch.setattr(meetings, "_post_notice", lambda r, text, label="Meeting assistant": posted.append((label, text)) or "posted")
    rows = (msg(1, 1, "We agreed the launch moves to January"), msg(2, 2, "@assistant summarise this"))
    model["reply"] = "The launch moves to January."
    assert roomai.answer(room(*rows), rows[-1]) == "posted"
    assert posted == [("Assistant", "The launch moves to January.")]
    assert "summarise this" in model["prompt"] and "@assistant" not in model["prompt"].split("Request from")[1]


def test_the_assistant_says_so_when_no_model_answers(model, monkeypatch):
    posted = []
    monkeypatch.setattr(meetings, "_post_notice", lambda r, text, label="Meeting assistant": posted.append(text))
    rows = (msg(1, 2, "@assistant summarise"),)
    model["reply"] = providers.ProviderFailure("down")
    roomai.answer(room(*rows), rows[-1])
    assert "could not reach a model" in posted[0]


# ------------------------------------------------------------------ the whole path, with a database

@pytest.mark.django_db
def test_gemini_books_a_meeting_the_room_agreed_and_answers_mentions(monkeypatch):
    from django.contrib.auth import get_user_model

    from workspace import provisioning
    from workspace.models import AuditEvent, Meeting, Membership, TeamMessage, TeamRoom

    monkeypatch.setenv("DOCUTRUST_AI_MODE", "cloud")
    monkeypatch.setattr(providers, "provider_catalog", lambda: {"providers": [
        {"id": "local", "label": "Local", "kind": "local", "external": False, "status": "unreachable", "available": False, "note": "", "models": ["tiny"], "default_model": "tiny"},
        {"id": "gemini", "label": "Gemini", "kind": "cloud", "external": True, "status": "ready", "available": True, "note": "", "models": ["gemini-test"], "default_model": "gemini-test"},
    ], "selected": {"provider": "gemini", "model": "gemini-test"}})
    seen = []

    def fake_generate(provider, model, system, prompt, temperature=0.1):
        seen.append((provider, system[:20], prompt))
        if "You take notes for a person" in system:
            return '{"title": "Budget call", "body": "Summary: launch moves.\\n- Ali emails the vendor Monday"}'
        if "decide whether the people have agreed a meeting" in system:
            ids = [int(i) for i in __import__("re").findall(r"^\[(\d+)\]", prompt, __import__("re").M)]
            return f'{{"action": "book", "starts": "2099-01-05 15:00", "proposal_id": {ids[0]}, "agree_ids": [{ids[-1]}], "title": "Budget review"}}'
        return "Decision: the budget review is on 5 January."

    monkeypatch.setattr(providers, "generate_text", fake_generate)

    User = get_user_model()
    workspace, owner = provisioning.create_workspace("Zz Beta", User.objects.create_user("zz_beta_owner", "zz_beta_owner@example.com", "x"), "Ayesha Owner")
    roles = provisioning.ensure_system_roles(workspace)
    member_role = next(r for code, r in roles.items() if code != "owner")
    other = Membership.objects.create(workspace=workspace, user=User.objects.create_user("zz_beta_b", "zz_beta_b@example.com", "x"), role=member_role,
                                      display_name="Bilal Member", email="zz_beta_b@example.com", username="bilal")
    chat = TeamRoom.objects.create(workspace=workspace, name="Ops", scope="workspace", meeting_assistant=True)

    first = TeamMessage.objects.create(room=chat, sender=owner, sender_label=owner.display_name, content="Can we meet on 5 January at 3pm about the budget?")
    meetings.watch_room(chat, first)
    assert not Meeting.objects.filter(room=chat).exists()  # a proposal alone books nothing
    second = TeamMessage.objects.create(room=chat, sender=other, sender_label=other.display_name, content="Works for me")
    notice = meetings.watch_room(chat, second)

    meeting = Meeting.objects.get(room=chat)
    assert meeting.title == "Budget review" and meeting.starts_at.year == 2099
    assert notice.content.startswith("Meeting scheduled: Budget review")
    sends = AuditEvent.objects.filter(workspace=workspace, event_type="ai.cloud_send")
    # One send for the proposal and one for the agreement; neither audit entry holds any message text
    assert sends.count() == 2 and {e.details["task"] for e in sends} == {"room_meeting"}
    assert "Can we meet" not in str([e.details for e in sends])

    ask = TeamMessage.objects.create(room=chat, sender=other, sender_label=other.display_name, content="@assistant what did we decide?")
    reply = meetings.watch_room(chat, ask)
    assert reply.sender_label == "Assistant" and "5 January" in reply.content
    assert AuditEvent.objects.filter(workspace=workspace, event_type="ai.cloud_send").count() == 3

    from workspace.models import Note

    jot = TeamMessage.objects.create(room=chat, sender=other, sender_label=other.display_name, content="@docutrust_ai take notes of this")
    confirmation = meetings.watch_room(chat, jot)
    note = Note.objects.get(owner=other)
    assert note.title == "Budget call" and "Ali emails the vendor" in note.body
    assert "Saved a private note for Bilal Member" in confirmation.content and "Ali emails" not in confirmation.content
    assert not Note.objects.filter(owner=owner).exists()  # notes are private to whoever asked

    # With the assistant off in a room, nothing is read or sent
    quiet = TeamRoom.objects.create(workspace=workspace, name="Quiet", scope="workspace", meeting_assistant=False)
    before = len(seen)
    meetings.watch_room(quiet, TeamMessage.objects.create(room=quiet, sender=other, sender_label="Bilal", content="@assistant hello"))
    assert len(seen) == before

    # The Owner's cloud switch stops it, and the fixed rules still work without a model
    workspace.allow_cloud = False
    workspace.save()
    before = len(seen)
    third = TeamMessage.objects.create(room=chat, sender=owner, sender_label=owner.display_name, content="Meeting on 6 January at 4pm to plan?")
    meetings.watch_room(chat, third)
    assert len(seen) == before
