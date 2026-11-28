"""Forms and letters, attendance, hierarchy visibility and the account export."""

import json
import os
from unittest.mock import patch

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "docutrust_site.settings")
django.setup()

from django.test import TestCase  # noqa: E402

from workspace import forms, providers  # noqa: E402
from workspace.hierarchy import subordinate_ids  # noqa: E402
from workspace.models import DemoPersona  # noqa: E402

API = "/api/workspace"


class FormsTests(TestCase):
    def post(self, path, payload, user="admin"):
        return self.client.post(f"{API}{path}", json.dumps(payload), content_type="application/json", HTTP_X_DEMO_USER=user)

    def test_clean_strips_markdown(self):
        out = forms.clean("## Title\n**Bold** text\n* item\n```\ncode\n```")
        self.assertNotIn("#", out)
        self.assertNotIn("**", out)
        self.assertIn("- item", out)

    def test_detect_needs_a_writing_verb(self):
        self.assertIsNone(forms.detect("What is the leave application policy?"))
        self.assertEqual(forms.detect("Write a leave application for Monday")["id"], "leave_application")
        self.assertEqual(forms.detect("Draft an email to finance about my reimbursement")["id"], "business_email")

    def test_generate_fills_profile_and_values_without_model(self):
        DemoPersona.objects.filter(username="admin").update(employee_id="HL-001")
        with patch.object(providers, "generate_text", side_effect=providers.ProviderUnavailable("local", "down")):
            response = self.post("/forms/generate/", {"template": "leave_application", "values": {
                "leave_type": "annual", "from_date": "2 December 2026", "to_date": "4 December 2026", "reason": "Family wedding.",
            }})
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertFalse(data["ai"])
        self.assertIn("2 December 2026", data["text"])
        self.assertNotIn("{", data["text"])
        self.assertIn("HL-", data["text"])

    def test_generate_reports_missing_fields(self):
        response = self.post("/forms/generate/", {"template": "leave_application", "values": {}})
        self.assertEqual(response.status_code, 400)
        self.assertIn("Leave type", response.json()["error"])

    def test_chat_request_returns_a_draft(self):
        with patch.object(providers, "generate_text", side_effect=providers.ProviderFailure("x")):
            response = self.post("/chats/", {"question": "Write an email to HR about my salary certificate", "provider": "local"})
        self.assertEqual(response.status_code, 201)
        reply = response.json()["messages"][1]
        self.assertTrue(reply["draft_title"])
        self.assertEqual(reply["citations"], [])


class HierarchyAndAttendanceTests(TestCase):
    def get(self, path, user="admin"):
        return self.client.get(f"{API}{path}", HTTP_X_DEMO_USER=user)

    def test_subordinates_exclude_peers_and_bosses(self):
        ceo, manager, employee = (DemoPersona.objects.get(username=u) for u in ("ceo", "manager", "employee"))
        self.assertIn(employee.pk, subordinate_ids(manager))
        self.assertIn(manager.pk, subordinate_ids(ceo))
        self.assertNotIn(ceo.pk, subordinate_ids(manager))
        self.assertEqual(subordinate_ids(employee), set())

    def test_manager_cannot_open_the_ceo_timeline(self):
        ceo = DemoPersona.objects.get(username="ceo")
        # Manager has no audit.view by default; grant it so only hierarchy is under test
        manager = DemoPersona.objects.get(username="manager")
        role = manager.role
        role.permissions = ["audit.view"]
        role.save()
        self.assertEqual(self.get(f"/audit/users/{ceo.pk}/", "manager").status_code, 403)
        employee = DemoPersona.objects.get(username="employee")
        self.assertEqual(self.get(f"/audit/users/{employee.pk}/", "manager").status_code, 200)

    def test_check_in_out_once_a_day_and_team_view(self):
        self.assertEqual(self.client.post(f"{API}/attendance/check-in/", HTTP_X_DEMO_USER="employee").status_code, 200)
        self.assertEqual(self.client.post(f"{API}/attendance/check-in/", HTTP_X_DEMO_USER="employee").status_code, 409)
        self.assertEqual(self.client.post(f"{API}/attendance/check-out/", HTTP_X_DEMO_USER="employee").status_code, 200)
        manager_view = self.get("/attendance/", "manager").json()
        self.assertTrue(any(p["display_name"] == DemoPersona.objects.get(username="employee").display_name and p["today"] for p in manager_view["people"]))
        ceo = DemoPersona.objects.get(username="ceo")
        self.assertEqual(self.get(f"/attendance/?member={ceo.pk}", "manager").status_code, 403)

    def test_export_contains_own_data_only(self):
        response = self.get("/account/export/", "employee")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(json.loads(response.content)["profile"]["username"], "employee")
