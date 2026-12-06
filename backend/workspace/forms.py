"""Forms, letters and emails: fixed layouts filled from the member's profile and what they say.

The model is given the layout and only the facts supplied; anything unknown becomes a blank
line (________) so nothing is invented. Output is cleaned to plain text, so it pastes into
a mail client or document without markdown symbols.
"""

import logging
import re
from datetime import date

from . import providers, router

PROFILE_KEYS = {"name", "designation", "department", "employee_id", "email", "phone", "address", "org", "date"}
GROUPS = {
    "leave_application": "HR", "resignation": "HR", "experience_letter": "HR", "salary_certificate": "HR", "noc_request": "HR",
    "offer_letter": "HR", "warning_letter": "HR", "relieving_letter": "HR",
    "expense_claim": "Finance", "payment_reminder": "Finance", "quotation_request": "Finance",
    "authority_letter": "Legal", "meeting_minutes": "Admin", "office_memo": "Admin", "general_letter": "Admin",
    "business_email": "Email", "follow_up_email": "Email", "complaint_email": "Email",
}
GROUP_ORDER = ["HR", "Finance", "Legal", "Admin", "Email", "Company"]
PLACEHOLDER = re.compile(r"\{([a-z][a-z0-9_]{0,30})\}")
logger = logging.getLogger(__name__)
BLANK = "________"
BLANK_RE = re.compile(r"(?<!_)_{8}(?!_)")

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
    {
        "id": "offer_letter", "name": "Job offer letter", "kind": "letter",
        "words": ["offer letter", "job offer", "offer of employment"],
        "fields": [
            ("candidate_name", "Candidate name", True, ""),
            ("job_title", "Job title", True, ""),
            ("salary", "Monthly salary (PKR)", True, "e.g. 120,000"),
            ("start_date", "Joining date", True, ""),
            ("probation", "Probation period", False, "e.g. 3 months"),
        ],
        "layout": """Date: {date}

To,
{candidate_name}

Subject: Offer of employment as {job_title}

Dear {candidate_name},

We are pleased to offer you the position of {job_title} at {org}. Your monthly salary will be PKR {salary} and your joining date will be {start_date}. The probation period is {probation}.

Please sign and return a copy of this letter to confirm your acceptance.

We look forward to welcoming you.

Sincerely,
{name}
{designation}
{org}

Accepted by: ____________     Date: ____________""",
    },
    {
        "id": "warning_letter", "name": "Warning letter", "kind": "letter",
        "words": ["warning letter", "disciplinary warning"],
        "fields": [
            ("employee_name", "Employee name", True, ""),
            ("incident_date", "Date of the incident", True, ""),
            ("issue", "What happened", True, "Facts only, one or two sentences"),
            ("expectation", "What must change", False, "e.g. arrive on time every day"),
        ],
        "layout": """Date: {date}

To,
{employee_name}

Subject: Formal warning

Dear {employee_name},

This letter is a formal warning about an incident on {incident_date}. {issue}

We expect {expectation}. Further incidents may lead to disciplinary action under company policy.

Sincerely,
{name}
{designation}

Employee acknowledgement: ____________     Date: ____________""",
    },
    {
        "id": "relieving_letter", "name": "Relieving letter", "kind": "letter",
        "words": ["relieving letter", "relieving certificate"],
        "fields": [
            ("employee_name", "Employee name", True, ""),
            ("position", "Position held", True, ""),
            ("joining_date", "Date joined", True, ""),
            ("last_day", "Last working day", True, ""),
        ],
        "layout": """Date: {date}

To Whom It May Concern

Subject: Relieving letter

This is to confirm that {employee_name} worked at {org} as {position} from {joining_date} to {last_day}. {employee_name} has been relieved of all duties with effect from {last_day} after handing over their responsibilities.

We wish them success in the future.

Sincerely,
{name}
{designation}
{org}""",
    },
    {
        "id": "payment_reminder", "name": "Payment reminder", "kind": "letter",
        "words": ["payment reminder", "invoice reminder", "overdue payment"],
        "fields": [
            ("client_name", "Client name", True, ""),
            ("invoice_no", "Invoice number", True, ""),
            ("amount", "Amount due (PKR)", True, ""),
            ("due_date", "Original due date", True, ""),
        ],
        "layout": """Date: {date}

To,
{client_name}

Subject: Reminder for invoice {invoice_no}

Dear {client_name},

Our records show that invoice {invoice_no} for PKR {amount}, due on {due_date}, is still unpaid. Please arrange the payment at your earliest convenience or let us know if there is a problem.

If you have already paid, please ignore this reminder and share the payment details so we can update our records.

Thank you.

Kind regards,
{name}
{designation}, {org}
{phone}""",
    },
    {
        "id": "quotation_request", "name": "Request for quotation", "kind": "letter",
        "words": ["quotation request", "request for quotation", "rfq", "request a quotation"],
        "fields": [
            ("vendor", "Vendor name", True, ""),
            ("items", "Items or service needed", True, "Quantities and specifications"),
            ("needed_by", "Needed by", False, ""),
        ],
        "layout": """Date: {date}

To,
{vendor}

Subject: Request for quotation

Dear Sir/Madam,

We would like a quotation for the following: {items}

Please include the unit price, taxes, delivery time and payment terms. We need the items by {needed_by}.

Thank you for your prompt reply.

Sincerely,
{name}
{designation}, {org}
{phone}""",
    },
    {
        "id": "authority_letter", "name": "Authority letter", "kind": "letter",
        "words": ["authority letter", "authorization letter", "authorisation letter"],
        "fields": [
            ("person_name", "Person being authorised", True, ""),
            ("task", "What they may do", True, "e.g. collect documents on our behalf"),
            ("valid_until", "Valid until", False, ""),
        ],
        "layout": """Date: {date}

To Whom It May Concern

Subject: Authority letter

I, {name}, {designation} at {org}, authorise {person_name} to {task}. This authority is valid until {valid_until}.

Please extend your full cooperation.

Sincerely,
{name}
{designation}, {org}
Phone: {phone}

Signature: ____________""",
    },
    {
        "id": "meeting_minutes", "name": "Meeting minutes", "kind": "form",
        "words": ["meeting minutes", "minutes of meeting", "minutes of the meeting"],
        "fields": [
            ("meeting_title", "Meeting title", True, ""),
            ("meeting_date", "Date and time", True, ""),
            ("attendees", "Attendees", True, "Names, separated by commas"),
            ("decisions", "Decisions", True, "What was agreed"),
            ("next_steps", "Next steps", False, "Who does what, by when"),
        ],
        "layout": """MEETING MINUTES
{org}

Meeting: {meeting_title}
Date and time: {meeting_date}
Attendees: {attendees}
Recorded by: {name}

Decisions:
{decisions}

Next steps:
{next_steps}""",
    },
    {
        "id": "office_memo", "name": "Office memo", "kind": "form",
        "words": ["memo", "office memo", "circular"],
        "fields": [
            ("memo_to", "To", True, "e.g. All staff"),
            ("memo_subject", "Subject", True, ""),
            ("message", "Message", True, "The main points"),
        ],
        "layout": """MEMO
{org}

Date: {date}
To: {memo_to}
From: {name}, {designation}
Subject: {memo_subject}

{message}""",
    },
    {
        "id": "follow_up_email", "name": "Follow-up email", "kind": "email",
        "words": ["follow-up email", "follow up email"],
        "fields": [
            ("recipient", "To", True, "Name or role"),
            ("subject", "Subject", True, ""),
            ("previous", "What you are following up on", True, "e.g. the proposal sent on 2 December"),
            ("message", "What you need", True, "A reply, a decision, a document"),
        ],
        "layout": """To: {recipient}
Subject: {subject}

Dear {recipient},

I am following up on {previous}. {message}

Thank you for your time.

Kind regards,
{name}
{designation}, {org}
{phone}""",
    },
    {
        "id": "complaint_email", "name": "Complaint email", "kind": "email",
        "words": ["complaint email"],
        "fields": [
            ("recipient", "To", True, "Name or role"),
            ("subject", "Subject", True, ""),
            ("issue", "What went wrong", True, "Facts and dates"),
            ("expected", "What you expect", True, "A refund, a fix, a reply"),
        ],
        "layout": """To: {recipient}
Subject: {subject}

Dear {recipient},

I am writing to raise a complaint. {issue}

I would appreciate it if you could {expected}. Please reply by return email with the next steps.

Kind regards,
{name}
{designation}, {org}
{phone}""",
    },
]

BY_ID = {t["id"]: t for t in TEMPLATES}

EXTRACT_SYSTEM = (
    "You read a short request and pull out facts for a form. Reply with one line per fact in the form key: value, "
    "using only the keys listed. Copy dates, amounts and names exactly as written. For a key that holds text "
    "(a message, reason, description or issue), copy every relevant detail of the request, not a fragment. "
    "Skip any key the request does not state. No other text."
)
# What each key means, for the model that reads the request. The labels on the Forms page stay short.
EXTRACT_HINTS = {
    "recipient": "who it is addressed to: a name or a role, for example IT Manager",
    "subject": "a short subject line of 3 to 8 words naming the request, for example Request for a replacement laptop",
    "message": "everything the email must say: what the writer asks for and why, with every detail",
    "reason": "the full reason the writer gives, with every detail",
    "description": "what it is for or what happened, with every detail",
    "issue": "what went wrong, with every detail and date",
    "expected": "what the writer wants done about it",
    "previous": "what the writer is following up on",
}
POLISH_SYSTEM = (
    "Rewrite the text as polite, formal workplace English: one to three complete sentences in the first person "
    "(I, my), the way the writer would put it in a letter or email. The text is {purpose}. Keep every fact exactly "
    "as given and add none: no dates, days, times, names or amounts that are not in the text. Reply with the "
    "rewritten text only: no quotation marks, no markdown, no greeting, no signature."
)
POLISH_PURPOSE = {
    "reason": "the reason for a request",
    "message": "the body of an email: what the writer asks for and why",
    "description": "a description for a form",
    "issue": "a description of a problem",
    "body": "the body of a letter",
}
POLISH_KEYS = ("reason", "message", "description", "issue")
EXTRA_KEYS = {"general_letter": [("subject_line", "a short subject"), ("recipient_line", "who it is addressed to"), ("body", "what the letter says")]}


def _public(t, custom=False):
    item = {
        "id": t["id"], "name": t["name"], "kind": t["kind"], "group": t.get("group") or GROUPS.get(t["id"], "Admin"),
        "fields": [{"key": k, "label": label, "required": req, "hint": hint} for k, label, req, hint in t["fields"]],
    }
    if custom:
        item.update(custom=True, body=t["body"])
    return item


def public_templates(workspace=None):
    items = [_public(t) for t in TEMPLATES]
    if workspace is not None:
        items += [_public(custom_template(c), True) for c in workspace.form_templates.all()]
    return items


def custom_fields(body):
    """The blanks a company template asks for: every {name} that is not already known from the person's profile."""
    seen = []
    for key in PLACEHOLDER.findall(body):
        if key not in PROFILE_KEYS and key not in seen:
            seen.append(key)
    return [(key, key.replace("_", " ").capitalize(), False, "") for key in seen]


def validate_custom_body(body):
    """Raise ValueError with a plain message when a company template cannot be filled safely."""
    rest = PLACEHOLDER.sub("", body)
    if "{" in rest or "}" in rest:
        raise ValueError("Use blanks like {client_name} with letters, numbers and underscores only. Remove any other curly brackets.")
    if len(set(PLACEHOLDER.findall(body))) > 20:
        raise ValueError("A template can have at most 20 different blanks.")


def custom_template(record):
    return {
        "id": f"custom:{record.pk}", "name": record.name, "kind": "letter", "group": record.group or "Company",
        "fields": custom_fields(record.body), "layout": record.body, "body": record.body, "words": [],
    }


def blank_count(text):
    return len(BLANK_RE.findall(text))


def letterhead(workspace, template):
    """The company header and footer for letters. Emails do not carry one."""
    if template.get("kind") == "email":
        return {"name": "", "address": "", "footer": ""}
    return {"name": workspace.letterhead_name, "address": workspace.letterhead_address, "footer": workspace.letterhead_footer}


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
    text = re.sub(r"(?<!\w)__(?!_)(.+?)(?<!_)__(?!\w)", r"\1", text)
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
        "org": persona.workspace.letterhead_name or persona.workspace.name,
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
    prompt = "Keys:\n" + "\n".join(f"{k}: {EXTRACT_HINTS.get(k, label)}" for k, label in keys) + f"\n\nRequest:\n{details}"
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


def _sentence(text):
    """Code-side tidy-up so a reason always reads as a sentence: capital first letter, closing full stop."""
    text = text.strip()
    if not text:
        return text
    text = text[0].upper() + text[1:]
    return text if text[-1] in ".!?" else text + "."


def _polish(text, provider, model, actor=None, key="reason"):
    if len(text) < 3:
        return text
    system = POLISH_SYSTEM.format(purpose=POLISH_PURPOSE.get(key, "part of a letter"))
    try:
        out = clean(router.run(actor, "form_draft", system, text, provider, model, temperature=0.2)[0])
    except (providers.ProviderUnavailable, providers.ProviderFailure):
        return text
    words = {w for w in re.findall(r"[\w']{4,}", text.lower())}
    kept = sum(1 for w in words if w in out.lower())
    clean_out = not re.search(r"\[|\{|dear |regards|sincerely|\n\n", out, re.I)
    # a one-word reason ("fever") may grow into a short sentence; longer text must stay about the same length
    if 10 < len(out) <= max(len(text) * 1.4 + 30, 90) and clean_out and (not words or kept / len(words) >= 0.7):
        return out
    return text


def _generate_english(persona, template, values, provider, model, details="", actor=None):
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
    if facts.get("leave_type"):
        # "Sick", "SICK LEAVE" and "sick leave" all read "sick leave" in the letter
        kind = re.sub(r"\s*leave\s*$", "", facts["leave_type"], flags=re.I).strip() or facts["leave_type"]
        facts["leave_type"] = kind.lower()
    for key in ("subject", "subject_line"):
        if facts.get(key):
            facts[key] = facts[key][:1].upper() + facts[key][1:]  # "replacement laptop" -> "Replacement laptop"
    to_polish = [k for k in POLISH_KEYS if k in facts] + (["body"] if template["id"] == "general_letter" else [])
    for key in to_polish:
        polished = _polish(facts[key], provider, model, actor, key)
        used = used or polished != facts[key]
        facts[key] = _sentence(polished) if key in POLISH_KEYS else polished
    return clean(fill(template["layout"], facts)), used


TRANSLATE_SYSTEM = (
    "Translate the letter into Roman Urdu: Urdu written in English letters, polite and formal, the way official letters are "
    "written in Pakistan. Keep every name, number, date, PKR amount, email address and every blank line (________) exactly as it is. "
    "Keep the same line breaks. Use formal wording that does not depend on the writer's gender, and never offer "
    "alternatives with a slash (such as ga/gi). Use only Urdu and English words. "
    "Reply with the translation only: no notes, no markdown, no quotation marks."
)


def _numbers(text):
    return sorted(re.findall(r"\d+(?:[,.:]\d+)*", text))


def to_roman_urdu(text, provider, model, actor=None):
    """Translate a finished draft. Returns (text, translated). Falls back to the English text if a fact changed."""
    reason = ""
    for _attempt in range(2):  # one retry: a busy provider or a changed number is usually fine the second time
        try:
            out = clean(router.run(actor, "form_draft", TRANSLATE_SYSTEM, text, provider, model, temperature=0.2)[0])
        except (providers.ProviderUnavailable, providers.ProviderFailure) as exc:
            reason = f"provider: {exc}"
            continue
        if not out:
            reason = "empty reply"
        elif _numbers(out) != _numbers(text):
            reason = "a number or date changed"
        elif blank_count(out) != blank_count(text) or "{" in out:
            reason = "a blank changed"
        elif re.search(r"\b\w+/\w+\b", out) and not re.search(r"\b\w+/\w+\b", text):
            reason = "gendered alternatives with a slash"
        else:
            return out, True
    logger.info("Roman Urdu draft fell back to English: %s", reason)
    return text, False


def generate(persona, template, values, provider, model, details="", actor=None, language="en"):
    """Return (text, used_model, language_used). The layout is always filled by code; the model only extracts, polishes and translates."""
    text, used = _generate_english(persona, template, values, provider, model, details, actor)
    if language == "ur":
        translated, ok = to_roman_urdu(text, provider, model, actor)
        return translated, used or ok, "ur" if ok else "en"
    return text, used, "en"
