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
