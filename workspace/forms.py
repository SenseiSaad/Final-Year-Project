"""Forms, letters and emails: fixed layouts filled from the member's profile and what they say.

The model is given the layout and only the facts supplied; anything unknown becomes a blank
line (________) so nothing is invented. Output is cleaned to plain text, so it pastes into
a mail client or document without markdown symbols.
"""

import re
from datetime import date

from . import providers, router

ORG = "Harbourline Logistics (Pvt.) Ltd."

# id, name, kind, what it is for, fields [(key, label, required, hint)], layout
TEMPLATES = [
    {
        "id": "leave_application", "name": "Leave application", "kind": "application",
        "words": ["leave application", "application for leave", "leave request", "apply for leave", "sick leave", "casual leave", "annual leave"],
        "fields": [
            ("leave_type", "Leave type", True, "Annual, sick or casual"),
            ("from_date", "From", True, "e.g. 2 December 2026"),
            ("to_date", "To", True, "e.g. 4 December 2026"),
            ("reason", "Reason", True, "One or two sentences"),
        ],
        "layout": """Date: {date}

To,
The Manager
{department}
{org}

Subject: Application for {leave_type} leave

Respected Sir/Madam,

I am writing to request {leave_type} leave from {from_date} to {to_date}. {reason}

I will hand over any pending work before I leave and remain reachable by phone if something urgent comes up.

Thank you for considering my request.

Yours sincerely,
{name}
{designation}, {department}
Employee ID: {employee_id}
Phone: {phone}""",
    },
    {
        "id": "resignation", "name": "Resignation letter", "kind": "letter",
        "words": ["resignation", "resign"],
        "fields": [
            ("last_day", "Last working day", True, "e.g. 31 December 2026"),
            ("reason", "Reason (optional)", False, "Leave blank to keep it neutral"),
        ],
        "layout": """Date: {date}

To,
The Manager
{department}
{org}

Subject: Resignation from the post of {designation}

Respected Sir/Madam,

I am writing to resign from my position as {designation}. My last working day will be {last_day}. {reason}

I will complete the handover of my duties before then. Thank you for the opportunity to work here.

Yours sincerely,
{name}
Employee ID: {employee_id}
Phone: {phone}""",
    },
    {
        "id": "experience_letter", "name": "Experience letter request", "kind": "application",
        "words": ["experience letter", "experience certificate"],
        "fields": [
            ("purpose", "Purpose", True, "e.g. for a new job application"),
            ("joining_date", "Date you joined", True, ""),
        ],
        "layout": """Date: {date}

To,
The HR Department
{org}

Subject: Request for an experience letter

Respected Sir/Madam,

I have worked at {org} as {designation} in the {department} department since {joining_date}. I request an experience letter {purpose}.

Thank you for your help.

Yours sincerely,
{name}
Employee ID: {employee_id}
Phone: {phone}""",
    },
    {
        "id": "salary_certificate", "name": "Salary certificate request", "kind": "application",
        "words": ["salary certificate", "salary letter", "salary slip request"],
        "fields": [("purpose", "Purpose", True, "e.g. for a bank account or visa")],
        "layout": """Date: {date}

To,
The HR Department
{org}

Subject: Request for a salary certificate

Respected Sir/Madam,

I am {designation} in the {department} department. I request a salary certificate {purpose}.

Thank you for your help.

Yours sincerely,
{name}
Employee ID: {employee_id}
Phone: {phone}""",
    },
    {
        "id": "expense_claim", "name": "Expense reimbursement", "kind": "form",
        "words": ["expense claim", "reimbursement", "expense form", "travel expense"],
        "fields": [
            ("expense_date", "Date of expense", True, ""),
            ("amount", "Amount (PKR)", True, "e.g. 18,500"),
            ("category", "Category", True, "Travel, meals, supplies"),
            ("description", "What it was for", True, ""),
        ],
        "layout": """EXPENSE REIMBURSEMENT FORM
{org}

Date submitted: {date}

Employee: {name}
Employee ID: {employee_id}
Department: {department}
Designation: {designation}

Expense date: {expense_date}
Category: {category}
Amount: PKR {amount}
Description: {description}

Receipts attached: Yes / No
Manager approval (required above PKR 40,000): ____________

Employee signature: ____________     Date: ____________""",
    },
    {
        "id": "business_email", "name": "Formal email", "kind": "email",
        "words": ["email", "e-mail", "mail to"],
        "fields": [
            ("recipient", "To", True, "Name or role"),
            ("subject", "Subject", True, ""),
            ("message", "What it should say", True, "The main points"),
        ],
        "layout": """To: {recipient}
Subject: {subject}

Dear {recipient},

{message}

Kind regards,
{name}
{designation}, {department}
{org}
{phone}""",
    },
    {
        "id": "noc_request", "name": "No objection certificate request", "kind": "application",
        "words": ["noc", "no objection"],
        "fields": [("purpose", "Purpose", True, "e.g. to attend a course")],
        "layout": """Date: {date}

To,
The HR Department
{org}

Subject: Request for a no objection certificate

Respected Sir/Madam,

I am {designation} in the {department} department. I request a no objection certificate {purpose}.

Thank you for your help.

Yours sincerely,
{name}
Employee ID: {employee_id}
Phone: {phone}""",
    },
    {
        "id": "general_letter", "name": "Other letter or application", "kind": "letter",
        "words": ["letter", "application", "request letter", "complaint"],
        "fields": [("details", "What it is about", True, "What the letter is about, who it goes to")],
        "layout": """Date: {date}

To,
{recipient_line}

Subject: {subject_line}

Respected Sir/Madam,

{body}

Yours sincerely,
{name}
{designation}, {department}
Phone: {phone}""",
    },
]

BY_ID = {t["id"]: t for t in TEMPLATES}

EXTRACT_SYSTEM = (
    "You read a short request and pull out facts for a form. Reply with one line per fact in the form key: value, "
    "using only the keys listed. Copy dates, amounts and names exactly as written. Skip any key the request does "
    "not state. No other text."
)
POLISH_SYSTEM = (
    "Rewrite the text as polite, formal workplace English in one to three sentences. Keep every fact exactly as given "
    "and add none. Reply with the rewritten text only: no quotation marks, no markdown, no greeting, no signature."
)
POLISH_KEYS = ("reason", "message", "description")
EXTRA_KEYS = {"general_letter": [("subject_line", "a short subject"), ("recipient_line", "who it is addressed to"), ("body", "what the letter says")]}


def public_templates():
    return [
        {
            "id": t["id"], "name": t["name"], "kind": t["kind"],
            "fields": [{"key": k, "label": label, "required": req, "hint": hint} for k, label, req, hint in t["fields"]],
        }
        for t in TEMPLATES
    ]


def detect(question):
    """The template a chat message is asking for, or None. Needs a writing verb so questions stay questions."""
    q = question.lower()
    if re.match(r"\s*(what|when|why|how|who|where|is|are|does|do|can you explain)\b", q):
        return None  # a question about a form or a policy is a question, not a request to draft one
    informal_leave = re.search(r"\b(chutti|chhutti|chuti|leave|day off)\b", q) and re.search(
        r"\b(chahiye|chahiyen|chahye|lena|leni|lunga|lungi|karni|karna|need|want|take|apply|request|off|arrange|grant|approve|book|submit|get)\b", q
    ) and not re.match(r"\s*(what|when|why|how|who|where|is|are|does|do|can you explain)\b", q)
    if informal_leave and not re.search(r"\b(policy|rules?|carry|balance|entitle\w*)\b", q):
        return BY_ID.get("leave_application")
    if not re.search(r"\b(write|draft|prepare|make|create|generate|compose|give me|need)\b", q):
        return None
    best, score = None, 0
    for template in TEMPLATES:
        for word in template["words"]:
            weight = len(word) + (100 if template["kind"] == "email" else 0)
            if word in q and weight > score:
                best, score = template, weight
    return best


def clean(text):
    text = re.sub(r"^```[a-z]*\n?|\n?```$", "", text.strip(), flags=re.M)
    text = re.sub(r"\*\*(.+?)\*\*", r"\1", text)
    text = re.sub(r"(?<!\w)__(.+?)__(?!\w)", r"\1", text)
    text = re.sub(r"^\s{0,3}#{1,6}\s*", "", text, flags=re.M)
    text = re.sub(r"^(\s*)[*•]\s+", r"\1- ", text, flags=re.M)
    text = text.replace("`", "")
    text = re.sub(r"[ \t]+\n", "\n", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def profile_facts(persona):
    return {
        "name": persona.display_name,
        "designation": persona.designation or persona.role.name,
        "department": persona.department.name if persona.department else "",
        "employee_id": persona.employee_id,
        "email": persona.email,
        "phone": persona.phone,
        "address": persona.address,
        "org": ORG,
        "date": date.today().strftime("%d %B %Y").lstrip("0"),
    }


class _Blank(dict):
    def __missing__(self, key):
        return "________"


def fill(layout, facts):
    return layout.format_map(_Blank({k: (v if v else "________") for k, v in facts.items()}))


def missing_required(template, values):
    return [label for key, label, req, _ in template["fields"] if req and not str(values.get(key, "")).strip()]


def _extract(template, details, provider, model, actor=None):
    keys = [(k, label) for k, label, _r, _h in template["fields"] if k != "details"] + EXTRA_KEYS.get(template["id"], [])
    allowed = {k for k, _ in keys}
    prompt = "Keys:\n" + "\n".join(f"{k}: {label}" for k, label in keys) + f"\n\nRequest:\n{details}"
    found = {}
    try:
        reply, _decision = router.run(actor, "form_draft", EXTRACT_SYSTEM, prompt, provider, model, scan=details, temperature=0)
    except (providers.ProviderUnavailable, providers.ProviderFailure):
        return found, False
    for line in reply.splitlines():
        key, _, value = line.partition(":")
        key, value = key.strip().lower().strip("-* "), value.strip().strip('"')
        value = re.sub(r"^(?:(?:to|subject|recipient|message|reason)\s*:\s*)+", "", value, flags=re.I).strip()
        if key in allowed and len(value) > 2 and not re.search(r"[{\[]|dear |regards|^(to|none|n/a|unknown)$", value, re.I):
            found[key] = value[:600]
    return found, True


def _polish(text, provider, model, actor=None):
    if len(text) < 12:
        return text
    try:
        out = clean(router.run(actor, "form_draft", POLISH_SYSTEM, text, provider, model, temperature=0.2)[0])
    except (providers.ProviderUnavailable, providers.ProviderFailure):
        return text
    words = {w for w in re.findall(r"[\w']{4,}", text.lower())}
    kept = sum(1 for w in words if w in out.lower())
    clean_out = not re.search(r"\[|\{|dear |regards|sincerely|\n\n", out, re.I)
    if 10 < len(out) <= len(text) * 1.4 + 30 and clean_out and (not words or kept / len(words) >= 0.7):
        return out
    return text


def generate(persona, template, values, provider, model, details="", actor=None):
    """Return (text, used_model). The layout is always filled by code; the model only extracts and polishes wording."""
    facts = {**profile_facts(persona), **{k: str(v).strip() for k, v in values.items() if str(v).strip()}}
    used = False
    if details:
        found, used = _extract(template, details, provider, model, actor)
        for key, value in found.items():
            facts.setdefault(key, value)
    if details:
        # Whatever the model could not pull out stays in the person's own words
        for key in ("message", "reason", "description", "purpose"):
            if any(key == k for k, *_ in template["fields"]) and key not in facts:
                facts[key] = details
                break
    if template["id"] == "general_letter":
        about = facts.get("details") or details
        facts.setdefault("recipient_line", "The Manager")
        facts.setdefault("subject_line", about[:70])
        facts.setdefault("body", about)
    to_polish = [k for k in POLISH_KEYS if k in facts] + (["body"] if template["id"] == "general_letter" else [])
    for key in to_polish:
        polished = _polish(facts[key], provider, model, actor)
        used = used or polished != facts[key]
        facts[key] = polished
    return clean(fill(template["layout"], facts)), used
