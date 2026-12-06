"""Workspace user model, decided before the first Django migration."""

from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """Login account. Workspace role and department live on ``workspace.Membership``."""

    class Roles(models.TextChoices):
        EMPLOYEE = "employee", "Employee"
        DEPARTMENT = "department", "Department"
        ADMIN = "admin", "Administrator"

    role = models.CharField(max_length=20, choices=Roles.choices, default=Roles.EMPLOYEE)
    department = models.CharField(max_length=120, blank=True, default="")
    must_change_password = models.BooleanField(default=False)

    def __str__(self) -> str:
        return self.get_username()
