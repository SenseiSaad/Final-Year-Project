"""When does a room's conversation count as a decided meeting?"""
import datetime

import pytest

from workspace import meetings

TZ = meetings.tz()
BASE = datetime.datetime(2026, 11, 30, 9, 0, tzinfo=TZ)  # a Monday morning


def convo(*rows):
    out = []
    for i, (sender, text) in enumerate(rows, start=1):
        out.append({"id": i, "sender_id": sender, "text": text, "at": BASE + datetime.timedelta(minutes=i)})
    return out


def test_a_proposal_then_an_agreement_books_it():
    d = meetings.decide(convo((1, "Can we meet Friday at 3pm to go over the budget?"), (2, "Works for me")))
    assert d["starts"] == datetime.datetime(2026, 12, 4, 15, 0, tzinfo=TZ)
    assert d["proposer_id"] == 1 and d["agree_ids"] == [2]


def test_roman_urdu_proposal_and_agreement():
    d = meetings.decide(convo((1, "kal 3 baje meeting rakhte hain?"), (2, "theek hai")))
    assert d["starts"] == datetime.datetime(2026, 12, 1, 15, 0, tzinfo=TZ)


def test_one_message_that_settles_it():
    d = meetings.decide(convo((1, "Confirmed: team meeting tomorrow at 10am")))
    assert d["starts"] == datetime.datetime(2026, 12, 1, 10, 0, tzinfo=TZ)


@pytest.mark.parametrize("rows", [
    [(1, "Can we meet Friday at 3pm?")],  # only a question
    [(1, "Can we meet Friday at 3pm?"), (1, "ok")],  # the proposer agreeing with themselves
    [(1, "Maybe a meeting Friday at 3pm"), (2, "ok")],  # tentative
    [(1, "Meeting Friday at 3pm?"), (2, "I can't, I'm busy"), (3, "ok")],  # someone objected
    [(1, "Meeting Friday at 3pm?"), (2, "maybe")],  # not an agreement
    [(1, "Let's talk about the meeting policy"), (2, "ok")],  # no day and time
    [(1, "Friday at 3pm is when the delivery arrives"), (2, "ok")],  # no meeting word
    [(1, "Meeting tomorrow at 3pm if the client agrees"), (2, "ok")],  # conditional
])
def test_these_are_not_decisions(rows):
    assert meetings.decide(convo(*rows)) is None


def test_the_day_is_read_from_when_it_was_said_not_when_it_is_read():
    old = [{"id": 1, "sender_id": 1, "text": "Meeting tomorrow at 3pm?", "at": BASE}, {"id": 2, "sender_id": 2, "text": "ok", "at": BASE + datetime.timedelta(days=3)}]
    assert meetings.decide(old)["starts"] == datetime.datetime(2026, 12, 1, 15, 0, tzinfo=TZ)


def test_cancel_phrases():
    assert meetings.CANCEL.search("Let's cancel the meeting")
    assert meetings.CANCEL.search("the call is called off")
    assert not meetings.CANCEL.search("Please cancel my subscription")
