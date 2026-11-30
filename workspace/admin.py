from django.contrib import admin

from .models import (
    AIMessage,
    AIThread,
    Announcement,
    AuditEvent,
    Membership,
    Department,
    DocumentChunk,
    Note,
    TeamMessage,
    TeamRoom,
    Workspace,
    WorkspaceDocument,
    WorkspaceRole,
)

admin.site.register([Department, WorkspaceRole, Membership, TeamRoom, Note])


@admin.register(Workspace)
class WorkspaceAdmin(admin.ModelAdmin):
    list_display = ("name", "kind", "website", "expected_size", "created_at")
    fields = ("name", "kind", "website", "expected_size", "is_protected", "limit_documents", "limit_storage_mb", "limit_questions_per_day")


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


for model in (AIThread, AIMessage, DocumentChunk, TeamMessage):
    admin.site.register(model)
