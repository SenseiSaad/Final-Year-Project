"""Runs the end-to-end sign-in and access self test on throw-away data."""

import io

from django.core.management import call_command
from django.test import TransactionTestCase


class AuthSelfTest(TransactionTestCase):
    def test_selftest_passes(self):
        out = io.StringIO()
        call_command("auth_selftest", stdout=out)
        text = out.getvalue()
        self.assertIn(" 0 failed", text, text)
