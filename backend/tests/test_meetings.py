"""Reading meeting and leave requests from informal English and Roman Urdu chat messages."""
import datetime

import pytest

from workspace import forms, meetings

TODAY = datetime.date(2026, 11, 30)  # a Monday


@pytest.mark.parametrize("text", [
    "Schedule a meeting with Ali tomorrow at 3pm",
    "kal 3 baje meeting rakho Sara ke saath",
    "Please set up a call with finance on Friday at 10:30",
    "Book a meeting about the budget on 5 December at 4pm",
])
def test_meeting_requests_are_detected(text):
    assert meetings.detect(text)


@pytest.mark.parametrize("text", [
    "What is the meeting policy?",
    "How many unused leave days can I carry over?",
    "When does a travel expense need approval?",
    "Explain how to call the help desk",
])
def test_normal_questions_trigger_no_meeting(text):
    assert not meetings.detect(text)


def test_relative_and_named_dates():
    assert meetings.parse_date("tomorrow at 3pm", TODAY) == datetime.date(2026, 12, 1)
    assert meetings.parse_date("kal subah", TODAY) == datetime.date(2026, 12, 1)
    assert meetings.parse_date("parso", TODAY) == datetime.date(2026, 12, 2)
    assert meetings.parse_date("on friday", TODAY) == datetime.date(2026, 12, 4)
    assert meetings.parse_date("monday", TODAY) == datetime.date(2026, 12, 7)  # the next one, never today
    assert meetings.parse_date("on 5 December", TODAY) == datetime.date(2026, 12, 5)
    assert meetings.parse_date("2026-12-24", TODAY) == datetime.date(2026, 12, 24)
    assert meetings.parse_date("schedule a meeting", TODAY) is None


def test_times():
    assert meetings.parse_time("at 3pm") == datetime.time(15, 0)
    assert meetings.parse_time("10:30") == datetime.time(10, 30)
    assert meetings.parse_time("12 am") == datetime.time(0, 0)
    assert meetings.parse_time("3 baje") == datetime.time(15, 0)
    assert meetings.parse_time("no time here") is None


@pytest.mark.parametrize("text", [
    "mujhe kal chutti chahiye",
    "I need a day off tomorrow",
    "I want to take leave on Friday",
    "chutti leni hai shaadi ke liye",
])
def test_informal_leave_requests_become_a_leave_application(text):
    assert forms.detect(text)["id"] == "leave_application"


@pytest.mark.parametrize("text", [
    "How many unused leave days can I carry over?",
    "What is the leave policy?",
    "Can you explain the leave rules?",
    "Can I work from home on Fridays?",
])
def test_leave_questions_stay_questions(text):
    assert forms.detect(text) is None


# ---- Google Calendar sign-in: a refresh token is turned into short-lived access tokens -------------------------

class _FakeGoogle:
    """Stands in for urllib.request.urlopen against Google's token endpoint."""

    def __init__(self, answers):
        self.answers, self.calls = list(answers), []

    def __call__(self, request, timeout=None):
        import io
        import json

        self.calls.append(request)
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return io.BytesIO(json.dumps(answer).encode())  # works as a context manager, like a real response


@pytest.fixture
def calendar_env(monkeypatch):
    for key in ("ACCESS_TOKEN", "CLIENT_ID", "CLIENT_SECRET", "REFRESH_TOKEN"):
        monkeypatch.delenv(f"DOCUTRUST_GCAL_{key}", raising=False)
    monkeypatch.setattr(meetings, "_token", {"value": "", "expires": 0.0})
    return monkeypatch


def test_calendar_is_off_without_settings(calendar_env):
    assert not meetings.calendar_configured()
    assert meetings.calendar_token() == ""


def test_a_given_access_token_is_used_as_is(calendar_env):
    calendar_env.setenv("DOCUTRUST_GCAL_ACCESS_TOKEN", "short-lived")
    assert meetings.calendar_configured()
    assert meetings.calendar_token() == "short-lived"


def test_refresh_token_mints_and_reuses_an_access_token(calendar_env):
    import urllib.parse

    for key, value in (("CLIENT_ID", "id-1"), ("CLIENT_SECRET", "secret-1"), ("REFRESH_TOKEN", "refresh-1")):
        calendar_env.setenv(f"DOCUTRUST_GCAL_{key}", value)
    google = _FakeGoogle([{"access_token": "minted-1", "expires_in": 3600}])
    calendar_env.setattr(meetings.urllib.request, "urlopen", google)
    assert meetings.calendar_configured()
    assert meetings.calendar_token() == "minted-1"
    assert meetings.calendar_token() == "minted-1"  # reused, not fetched again
    assert len(google.calls) == 1
    sent = urllib.parse.parse_qs(google.calls[0].data.decode())
    assert sent["grant_type"] == ["refresh_token"] and sent["refresh_token"] == ["refresh-1"]
    assert google.calls[0].full_url == meetings.GOOGLE_TOKEN_URL


def test_a_refused_refresh_means_no_calendar_event(calendar_env):
    import urllib.error

    for key in ("CLIENT_ID", "CLIENT_SECRET", "REFRESH_TOKEN"):
        calendar_env.setenv(f"DOCUTRUST_GCAL_{key}", "x")
    refused = urllib.error.HTTPError(meetings.GOOGLE_TOKEN_URL, 400, "invalid_grant", {}, None)
    calendar_env.setattr(meetings.urllib.request, "urlopen", _FakeGoogle([refused]))
    assert meetings.calendar_token() == ""
