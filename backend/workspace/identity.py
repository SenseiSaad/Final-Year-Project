"""Sign-in names. Everyone signs in as ``username@company.vercel.app``.

The company part is chosen once when an organization is created and is unique across the platform. People on a solo
account use ``username@solo.vercel.app``. Real email addresses (and verification) come later; until then this name is
what a person types to sign in, and it is stored in the same place an email used to be.
"""
import re

from django.utils.text import slugify

DOMAIN = "vercel.app"
SOLO = "solo"
RESERVED = {
    SOLO, "admin", "administrator", "www", "api", "app", "mail", "email", "support", "help", "status", "root", "login",
    "signup", "docutrust", "docutrustai", "vercel", "workspace", "system", "staff", "test",
}
HANDLE_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{1,28}[a-z0-9]$")
SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{1,28}[a-z0-9]$")


def clean_handle(value):
    """The part before the @. Lowercase letters, numbers, dot, dash and underscore; 3 to 30 characters."""
    handle = str(value or "").strip().lower()
    if not HANDLE_RE.match(handle) or ".." in handle:
        raise ValueError("Username must be 3 to 30 characters: letters, numbers, dots, dashes or underscores, starting and ending with a letter or number.")
    return handle


def clean_slug(value):
    """The company part. Lowercase letters, numbers and dashes; 3 to 30 characters."""
    slug = str(value or "").strip().lower()
    if not SLUG_RE.match(slug) or "--" in slug:
        raise ValueError("Company address must be 3 to 30 characters: letters, numbers or single dashes, starting and ending with a letter or number.")
    if slug in RESERVED:
        raise ValueError("That company address is reserved. Choose another.")
    return slug


def slug_from_name(name):
    """A starting suggestion for the company address from the organization's name."""
    return slugify(str(name or "")).replace("_", "-")[:30].strip("-")


def domain(workspace):
    return f"{workspace.slug or SOLO}.{DOMAIN}"


def build(handle, workspace_or_slug):
    slug = workspace_or_slug if isinstance(workspace_or_slug, str) else (workspace_or_slug.slug or SOLO)
    return f"{handle}@{slug}.{DOMAIN}"


def deliverable(address):
    """True for a real mailbox. Sign-in names (name@company.vercel.app) are not inboxes, so mail to them is skipped
    until the person adds a contact email in Account."""
    address = str(address or "").strip().lower()
    return "@" in address and not address.endswith(f".{DOMAIN}")


def normalize_login(raw):
    """What someone typed at sign-in, as the stored name. ``ayesha@acme`` and ``ayesha@acme.vercel.app`` are the same."""
    text = str(raw or "").strip().lower()[:254]
    suffix = f".{DOMAIN}"
    if text.endswith(suffix):
        text = text[: -len(suffix)]
    if text.count("@") == 1 and all(text.split("@")):
        return text + suffix
    return text
