"""Create the permanent "DocuTrust" workspace and its Owner. Safe to run again."""

import getpass
import os

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.core.validators import validate_email
from django.db import transaction

from workspace.models import Membership, Workspace
from workspace.provisioning import create_workspace

NAME = "DocuTrust"


class Command(BaseCommand):
    help = "Create the protected DocuTrust workspace with its Owner (OWNER_EMAIL, OWNER_PASSWORD or prompts)."

    def handle(self, *args, **options):
        email = (os.environ.get("OWNER_EMAIL") or input("Owner email: ")).strip().lower()
        try:
            validate_email(email)
        except ValidationError:
            raise CommandError("OWNER_EMAIL is not a valid email address.") from None
        User = get_user_model()
        existing = Workspace.objects.filter(name=NAME, is_protected=True).first()
        if existing:
            owner = Membership.objects.filter(workspace=existing, role__code="owner").select_related("user").first()
            if owner and owner.user.username.lower() == email:
                self.stdout.write("The DocuTrust workspace and its Owner already exist. Nothing changed.")
                return
            raise CommandError("The DocuTrust workspace already exists with a different Owner.")
        if User.objects.filter(username__iexact=email).exists():
            raise CommandError("That email already has an account in another workspace.")
        password = os.environ.get("OWNER_PASSWORD") or getpass.getpass("Owner password: ")
        try:
            validate_password(password)
        except ValidationError as exc:
            raise CommandError(" ".join(exc.messages)) from None
        with transaction.atomic():
            user = User.objects.create_user(username=email, email=email, password=password)
            create_workspace(NAME, user, "Owner", protected=True)
        self.stdout.write(f"Created the protected DocuTrust workspace with Owner {email}.")
