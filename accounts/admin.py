from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User


@admin.register(User)
class WorkspaceUserAdmin(UserAdmin):
    list_display = ("username", "workspace", "is_staff", "is_superuser", "is_active", "date_joined")
    list_filter = ("is_staff", "is_superuser", "is_active")
    search_fields = ("username", "email", "membership__display_name", "membership__workspace__name")
    list_select_related = ("membership__workspace",)
    list_per_page = 25
    fieldsets = UserAdmin.fieldsets + (("Workspace login", {"fields": ("must_change_password",)}),)

    @admin.display(description="Workspace", ordering="membership__workspace__name")
    def workspace(self, obj):
        member = getattr(obj, "membership", None)
        return member.workspace.name if member else "None (dashboard only)"
