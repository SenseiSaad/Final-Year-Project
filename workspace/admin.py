from django.apps import apps
from django.contrib import admin, messages
from django.db.models import Count
from django.utils import timezone
from django.utils.html import format_html

from .models import (
    AIMessage,
    AIThread,
    Announcement,
    AuditEvent,
    Membership,
    Department,
    DocumentChunk,
    FormTemplate,
    Note,
    TeamMessage,
    TeamRoom,
    Workspace,
    WorkspaceDocument,
    WorkspaceRole,
)

admin.site.site_header = "DocuTrust AI administration"
admin.site.site_title = "DocuTrust AI admin"
admin.site.index_title = "Dashboard"

admin.site.register([Department, WorkspaceRole, TeamRoom, Note])


@admin.register(Membership)
class MembershipAdmin(admin.ModelAdmin):
    list_display = ("display_name", "username", "workspace", "role", "department", "status", "strikes")
    list_filter = ("status", "role")
    search_fields = ("display_name", "username", "user__email", "workspace__name")
    list_select_related = ("workspace", "role", "department")


@admin.register(Workspace)
class WorkspaceAdmin(admin.ModelAdmin):
    list_display = ("name", "kind", "plan", "people", "documents", "is_protected", "created_at")
    list_filter = ("kind", "plan", "is_protected")
    search_fields = ("name", "company_code")
    readonly_fields = ("company_code", "created_at")
    fields = (
        "name", "kind", "plan", "company_code", "website", "expected_size", "is_protected",
        "limit_documents", "limit_storage_mb", "limit_questions_per_day", "allow_cloud", "ai_priority",
        "letterhead_name", "letterhead_address", "letterhead_footer", "created_at",
    )

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(_people=Count("memberships", distinct=True), _documents=Count("documents", distinct=True))

    @admin.display(description="People", ordering="_people")
    def people(self, obj):
        return obj._people

    @admin.display(description="Documents", ordering="_documents")
    def documents(self, obj):
        return obj._documents

    # Deleting a workspace removes its people and accounts too, in the order the database needs (see provisioning.py)
    def get_deleted_objects(self, objs, request):
        notes, protected = [], []
        for workspace in objs:
            if workspace.is_protected:
                protected.append(format_html("{} is protected. Untick Protected on the workspace, save, then delete it.", workspace.name))
            else:
                notes.append(format_html("Workspace {} with all its people and their accounts, documents, chats, rooms and logs", workspace.name))
        return notes, {"workspaces": len(objs)}, set(), protected

    def delete_model(self, request, obj):
        from .provisioning import purge_workspace

        purge_workspace(obj)

    def delete_queryset(self, request, queryset):
        from .provisioning import purge_workspace

        for workspace in list(queryset):
            try:
                purge_workspace(workspace)
            except ValueError as exc:
                self.message_user(request, f"{workspace.name}: {exc}", messages.ERROR)


@admin.register(Announcement)
class AnnouncementAdmin(admin.ModelAdmin):
    list_display = ("title", "level", "pinned", "author_label", "created_at")


@admin.register(WorkspaceDocument)
class WorkspaceDocumentAdmin(admin.ModelAdmin):
    list_display = ("title", "owner_label", "department", "access_mode", "created_at")
    readonly_fields = ("sha256", "size_bytes", "mime_type")


@admin.register(AuditEvent)
class AuditEventAdmin(admin.ModelAdmin):
    """Read-only: the chain must only ever be extended by the application."""

    list_display = ("sequence", "timestamp", "actor_label", "event_type", "object_type", "object_id")
    list_filter = ("event_type",)
    search_fields = ("actor_label", "event_type")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False



@admin.register(FormTemplate)
class FormTemplateAdmin(admin.ModelAdmin):
    list_display = ("name", "group", "workspace", "created_at")
    list_filter = ("group",)
    search_fields = ("name", "workspace__name")


# Every other table is listed so nothing is hidden from the dashboard. Login tokens are left out on purpose.
for model in apps.get_app_config("workspace").get_models():
    if not admin.site.is_registered(model) and model.__name__ not in {"RefreshToken", "PasswordResetToken", "StoredFile"}:
        admin.site.register(model)


def dashboard_context():
    from accounts.models import User
    from .plans import PLANS

    start = timezone.localtime().replace(hour=0, minute=0, second=0, microsecond=0)
    kinds = dict(Workspace.objects.values_list("kind").annotate(n=Count("id")))
    plan_counts = dict(Workspace.objects.values_list("plan").annotate(n=Count("id")))
    cards = [
        ("Workspaces", Workspace.objects.count()),
        ("Organizations", kinds.get("organization", 0)),
        ("Solo accounts", kinds.get("solo", 0)),
        ("People", Membership.objects.count()),
        ("Documents", WorkspaceDocument.objects.count()),
        ("Questions today", AIMessage.objects.filter(kind="user", created_at__gte=start).count()),
        ("Cloud AI sends today", AuditEvent.objects.filter(event_type="ai.cloud_send", timestamp__gte=start).count()),
        ("Rate limit hits today", AuditEvent.objects.filter(event_type="abuse.rate_limited", timestamp__gte=start).count()),
        ("Staff logins", User.objects.filter(is_staff=True).count()),
    ]
    return {
        "cards": [{"label": label, "value": value} for label, value in cards],
        "plans": [{"label": f"{plan['label']} (PKR {plan['price_pkr']:,})", "count": plan_counts.get(key, 0)} for key, plan in PLANS.items()],
        "recent": Workspace.objects.order_by("-created_at")[:6],
    }


_original_index = admin.site.index


def _index(request, extra_context=None):
    return _original_index(request, {**(extra_context or {}), "dashboard": dashboard_context()})


admin.site.index = _index
