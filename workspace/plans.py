"""Plans and their limits, priced in Pakistani rupees.

This is the server's source of truth for what each plan allows. There is no payment flow yet: the Owner of the platform
sets a workspace's plan in the Django admin, and the limits below take effect immediately.

Prices are monthly, in PKR, before tax. They are a first proposal, sized so that the Gemini cost of a fully used plan
stays well under its price (a cloud answer costs roughly PKR 0.3 to 1.5 depending on its length and the model).

Order of precedence for any limit: a value set on the workspace itself, then an environment override
(``DOCUTRUST_LIMIT_<NAME>``), then the plan.
"""
import os

PLANS = {
    "free": {
        "label": "Free", "price_pkr": 0, "for": "Trying DocuTrust with your own files",
        "members": 3, "documents": 25, "documents_per_member": 25, "storage_mb": 100, "questions_per_day": 40,
        "cloud_sends_per_day": 60, "cloud_sends_per_member_per_day": 30,
    },
    "solo_pro": {
        "label": "Solo Pro", "price_pkr": 1_499, "for": "One person with a growing library",
        "members": 1, "documents": 300, "documents_per_member": 300, "storage_mb": 2_048, "questions_per_day": 200,
        "cloud_sends_per_day": 250, "cloud_sends_per_member_per_day": 250,
    },
    "team": {
        "label": "Team", "price_pkr": 7_999, "for": "Small teams up to 15 people",
        "members": 15, "documents": 1_000, "documents_per_member": 50, "storage_mb": 10_240, "questions_per_day": 800,
        "cloud_sends_per_day": 1_000, "cloud_sends_per_member_per_day": 120,
    },
    "business": {
        "label": "Business", "price_pkr": 24_999, "for": "Companies up to 75 people",
        "members": 75, "documents": 5_000, "documents_per_member": 50, "storage_mb": 51_200, "questions_per_day": 4_000,
        "cloud_sends_per_day": 5_000, "cloud_sends_per_member_per_day": 200,
    },
}
DEFAULT_PLAN = "free"
CHOICES = [(key, f"{plan['label']} (PKR {plan['price_pkr']:,}/month)") for key, plan in PLANS.items()]
OWN_FIELD = {"documents": "limit_documents", "storage_mb": "limit_storage_mb", "questions_per_day": "limit_questions_per_day"}


def plan_of(workspace):
    return PLANS.get(getattr(workspace, "plan", "") or DEFAULT_PLAN, PLANS[DEFAULT_PLAN])


def limit(workspace, key):
    own = getattr(workspace, OWN_FIELD[key], None) if key in OWN_FIELD else None
    if own:
        return own
    raw = os.environ.get(f"DOCUTRUST_LIMIT_{key.upper()}")
    if raw:
        try:
            return max(1, int(raw))
        except ValueError:
            pass
    return plan_of(workspace)[key]


def describe(workspace):
    """What the workspace's plan allows, for the usage page and the admin."""
    key = getattr(workspace, "plan", "") or DEFAULT_PLAN
    plan = plan_of(workspace)
    return {
        "id": key, "label": plan["label"], "price_pkr": plan["price_pkr"],
        "limits": {name: limit(workspace, name) for name in ("members", "documents", "documents_per_member", "storage_mb", "questions_per_day", "cloud_sends_per_day", "cloud_sends_per_member_per_day")},
    }
