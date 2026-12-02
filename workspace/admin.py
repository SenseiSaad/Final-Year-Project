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



class NoAddAdmin(admin.ModelAdmin):
    """Records the application creates itself. Adding one by hand would skip the rules that keep it consistent."""

    list_per_page = 25

    def has_add_permission(self, request):
        return False


for _model in (Department, WorkspaceRole, TeamRoom, Note):
    admin.site.register(_model, type(f"{_model.__name__}Admin", (NoAddAdmin,), {}))


@admin.register(Membership)
class MembershipAdmin(NoAddAdmin):
    list_display = ("display_name", "username", "workspace", "role", "department", "status", "strikes")
    list_filter = ("status", "role")
    search_fields = ("display_name", "username", "user__email", "workspace__name")
    list_select_related = ("workspace", "role", "department")


@admin.register(Workspace)
class WorkspaceAdmin(NoAddAdmin):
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
class WorkspaceDocumentAdmin(NoAddAdmin):
    list_display = ("title", "workspace", "owner_label", "department", "access_mode", "created_at")
    list_filter = ("access_mode",)
    search_fields = ("title", "owner_label", "workspace__name")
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
        admin.site.register(model, type(f"{model.__name__}Admin", (NoAddAdmin,), {}))


# What each table is, in plain words, and what happens when you open, add or delete in it.
# (label, description, what deleting does or a warning). Models listed here appear on the dashboard in this order.
SECTIONS = [
    ("Customers", "Who is using the product.", [
        ("workspace.workspace", "Every company and solo account. Open one to change its plan, limits or letterhead, or to protect it.", "Delete wipes the workspace with all its people, accounts, documents, chats and logs."),
        ("workspace.membership", "Each person's place in a workspace: role, department and status. Open one to move, freeze or restore someone.", "Delete removes the person from that workspace."),
        ("workspace.workspacerole", "The roles inside each workspace (Owner, Admin, Manager and so on) and what each may do.", "Change with care: it changes what everyone in that role can do."),
        ("workspace.department", "Departments inside each workspace.", "Delete is blocked while people still belong to it."),
        ("workspace.invite", "Invitation links sent by workspace admins, used or still open.", "Delete cancels an open invitation."),
    ]),
    ("Documents", "What people uploaded and who can read it.", [
        ("workspace.workspacedocument", "Uploaded files with their owner, department and access settings.", "Delete removes the file, its search text and its versions."),
        ("workspace.documentversion", "Earlier copies of a document after it was replaced.", "Delete removes that old copy only."),
        ("workspace.documentchunk", "The small text pieces the assistant searches. Made automatically on upload.", "Delete makes that document unsearchable until it is uploaded again."),
        ("workspace.documentshare", "Documents shared between companies by company code.", "Delete stops the share."),
        ("workspace.note", "Private notes people keep in their workspace.", "Delete removes the note."),
        ("workspace.announcement", "Notices posted to a whole workspace.", "Delete removes the notice."),
    ]),
    ("AI and chat", "Conversations with the assistant and in team rooms.", [
        ("workspace.aithread", "Assistant conversations, one per chat.", "Delete removes the chat and all its messages."),
        ("workspace.aimessage", "The questions and answers inside those chats.", "Delete removes that message."),
        ("workspace.teamroom", "Team chat rooms.", "Delete removes the room and its messages."),
        ("workspace.teammessage", "Messages written in team rooms.", "Delete removes that message."),
        ("workspace.meeting", "Meetings the room assistant booked.", "Delete removes the booking."),
        ("workspace.roomtyping", "Short-lived 'is typing' markers. Safe to ignore.", "Nothing to manage here."),
    ]),
    ("Letters and forms", "Wording saved by companies.", [
        ("workspace.formtemplate", "Letter and form templates written by each company, with their blanks.", "Delete removes the template. Letters already written are not changed."),
    ]),
    ("Logs and attendance", "The record of what happened.", [
        ("workspace.auditevent", "The tamper-evident history of sign-ins, uploads, questions, shares and refusals. View only.", "Cannot be edited or deleted here. It goes only when its workspace is wiped."),
        ("workspace.attendancerecord", "Daily check-in and check-out times.", "Delete removes that day's record."),
        ("workspace.attendanceevaluation", "Monthly absence checks that give strikes.", "Delete removes that month's result."),
    ]),
    ("Access to this dashboard", "Logins and what they may do.", [
        ("accounts.user", "Every login: workspace people and staff. Tick Staff status to let someone open this dashboard, Superuser to let them do everything.", "Delete removes the login and the person's place in their workspace."),
        ("auth.group", "Named sets of permissions for limited staff, for example a Support group that can view but not delete.", "Delete removes the group; people in it lose those permissions."),
    ]),
    ("Website", "Leftovers from the public site.", [
        ("site_pages.earlyaccessrequest", "Early-access sign-ups. The form was removed from the website, so this is no longer used.", "Safe to delete everything here."),
    ]),
]
LABELS = {"workspace.formtemplate": "Company templates", "workspace.membership": "People", "workspace.aithread": "AI chats", "workspace.aimessage": "AI messages",
          "workspace.roomtyping": "Typing markers", "workspace.workspacedocument": "Documents", "workspace.workspacerole": "Roles", "workspace.documentchunk": "Search text"}


def dashboard_sections(request):
    from django.urls import reverse

    sections = []
    for title, blurb, items in SECTIONS:
        rows = []
        for label, description, warning in items:
            model = apps.get_model(label)
            model_admin = admin.site._registry.get(model)
            if model_admin is None:
                continue
            perms = model_admin.get_model_perms(request)
            if not perms.get("view") and not perms.get("change"):
                continue
            app, name = model._meta.app_label, model._meta.model_name
            rows.append({
                "name": LABELS.get(label, model._meta.verbose_name_plural.capitalize()), "description": description, "warning": warning,
                "count": model._default_manager.count(), "url": reverse(f"admin:{app}_{name}_changelist"),
                "add_url": reverse(f"admin:{app}_{name}_add") if perms.get("add") else "",
                "open_label": "Open" if perms.get("change") else "View",
            })
        if rows:
            sections.append({"title": title, "blurb": blurb, "rows": rows})
    return sections


def dashboard_context(request):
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
        "sections": dashboard_sections(request),
    }


_original_index = admin.site.index


def _index(request, extra_context=None):
    return _original_index(request, {**(extra_context or {}), "dashboard": dashboard_context(request)})


admin.site.index = _index
