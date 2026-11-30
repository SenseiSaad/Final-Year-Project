"""Stops messages that contain credentials or sensitive personal data before they are saved or sent to a model.

Only the kinds of thing found are recorded in the audit log, never the text itself.
"""
import re

PATTERNS = [
    ("a private key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("an API key or token", re.compile(r"\b(?:sk-[A-Za-z0-9_-]{20,}|AIza[0-9A-Za-z_-]{35}|ghp_[A-Za-z0-9]{36}|gho_[A-Za-z0-9]{36}|AKIA[0-9A-Z]{16}|xox[abprs]-[A-Za-z0-9-]{10,}|eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,})")),
    ("an IBAN", re.compile(r"\b[A-Z]{2}\d{2}[A-Z]{4}\d{14,20}\b")),
    ("a social security number", re.compile(r"\b\d{3}-\d{2}-\d{4}\b")),
]
CNIC = re.compile(r"\b\d{5}-\d{7}-\d\b|\bcnic\D{0,12}\d{13}\b", re.I)
CARD = re.compile(r"\b(?:\d[ -]?){13,19}\b")
# "password: x" with any value, or "password is x" when the value looks like a secret (has a digit or symbol)
SECRET_ASSIGN = re.compile(r"\b(?:password|passwd|pwd|passcode|pin|secret|api[ _-]?key|token)\b\s*(?:[:=]|\bis\b)\s*(\S{4,})", re.I)


def luhn(number):
    digits = [int(c) for c in number if c.isdigit()]
    if not 14 <= len(digits) <= 19:  # 13 digits is too often a barcode or a national ID
        return False
    total = 0
    for i, d in enumerate(reversed(digits)):
        if i % 2:
            d = d * 2 - 9 if d * 2 > 9 else d * 2
        total += d
    return total % 10 == 0


def scan(text):
    """The kinds of sensitive content found in the text, in a stable order."""
    found = []
    for label, pattern in PATTERNS:
        if pattern.search(text):
            found.append(label)
    if CNIC.search(text):
        found.append("a national ID number (CNIC)")
    without_ids = CNIC.sub(" ", text)
    if any(luhn(m.group()) for m in CARD.finditer(without_ids)):
        found.append("a payment card number")
    for m in SECRET_ASSIGN.finditer(text):
        raw = m.group(0).lower()
        value = m.group(1)
        explicit = ":" in raw[: raw.find(value.lower())] or "=" in raw[: raw.find(value.lower())]
        if explicit or re.search(r"[\d\W]", value.strip(".,;!?")):
            found.append("a password or secret")
            break
    return found


def message_for(labels):
    kinds = " and ".join(labels) if len(labels) < 3 else ", ".join(labels[:-1]) + " and " + labels[-1]
    return f"This message looks like it contains {kinds}. Remove it and send again. Nothing was sent or saved."
