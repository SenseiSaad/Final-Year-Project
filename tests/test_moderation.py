"""Credentials and personal data are caught; ordinary work messages are not."""
import pytest

from workspace import moderation


@pytest.mark.parametrize("text, kind", [
    ("here is the key sk-abcdefghijklmnopqrstuvwxyz123456", "an API key or token"),
    ("use AIzaSyA1234567890abcdefghijklmnopqrstuvw for maps", "an API key or token"),
    ("-----BEGIN RSA PRIVATE KEY-----\nMIIE", "a private key"),
    ("password: hunter22", "a password or secret"),
    ("my password is Summer2026!", "a password or secret"),
    ("wifi pwd = abcd", "a password or secret"),
    ("card 4111 1111 1111 1111 expires 12/28", "a payment card number"),
    ("cnic 35202-1234567-1", "a national ID number (CNIC)"),
    ("iban PK36SCBL0000001123456702", "an IBAN"),
    ("ssn 123-45-6789", "a social security number"),
])
def test_sensitive_content_is_flagged(text, kind):
    assert kind in moderation.scan(text)


@pytest.mark.parametrize("text", [
    "How many unused leave days can I carry over?",
    "The password policy says 10 characters minimum",
    "my password is incorrect again",
    "Order 1234 5678 9012 3456 was shipped",  # fails the Luhn check, so it is not a card
    "Meeting at 3pm on 12/05/2026 about invoice 20260451",
    "Call me on 0300-1234567 later",
])
def test_ordinary_messages_pass(text):
    assert moderation.scan(text) == []


def test_the_message_names_what_was_found_but_never_the_text():
    text = moderation.message_for(["a password or secret", "an IBAN"])
    assert "password or secret and an IBAN" in text and "Nothing was sent or saved" in text


def test_luhn():
    assert moderation.luhn("4111 1111 1111 1111") and not moderation.luhn("4111 1111 1111 1112")
