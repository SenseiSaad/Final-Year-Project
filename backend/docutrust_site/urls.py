from django.contrib import admin
from django.http import JsonResponse
from django.urls import path

from site_pages import views as site_views
from workspace import auth_views as a
from workspace import views as w

# The public website lives in web/ (Next.js). Django serves early-access, the admin
# and the demo workspace API. Uploaded files are only served through the API.
def root(request):
    return JsonResponse({"service": "DocuTrust API", "status": "ok", "workspace": "/api/workspace/bootstrap/", "admin": "/admin/"})


def health(request):
    """Public liveness check used by the website's status page."""
    from django.http import JsonResponse

    return JsonResponse({"status": "ok"})


urlpatterns = [
    path("", root, name="root"),
    path("api/workspace/health/", health, name="health"),
    path("api/early-access/", site_views.early_access, name="early_access"),
    path("api/workspace/auth/signup/", a.signup, name="auth_signup"),
    path("api/workspace/auth/login/", a.login, name="auth_login"),
    path("api/workspace/auth/logout/", a.logout, name="auth_logout"),
    path("api/workspace/auth/refresh/", a.refresh, name="auth_refresh"),
    path("api/workspace/auth/me/", a.me, name="auth_me"),
    path("api/workspace/auth/change-password/", a.change_password, name="auth_change_password"),
    path("api/workspace/auth/forgot/", a.forgot, name="auth_forgot"),
    path("api/workspace/auth/reset/", a.reset, name="auth_reset"),
    path("api/workspace/auth/accept-invite/", a.accept_invite, name="auth_accept_invite"),
    path("api/workspace/settings/", a.workspace_settings, name="workspace_settings"),
    path("api/workspace/invites/", a.invites, name="workspace_invites"),
    path("api/workspace/invites/<int:invite_id>/revoke/", a.invite_revoke, name="workspace_invite_revoke"),
    path("api/workspace/members/<int:member_id>/deactivate/", a.member_deactivate, name="workspace_member_deactivate"),
    path("api/workspace/members/<int:member_id>/reactivate/", a.member_reactivate, name="workspace_member_reactivate"),
    path("api/workspace/bootstrap/", w.bootstrap, name="workspace_bootstrap"),
    path("api/workspace/ai-settings/", w.ai_settings, name="workspace_ai_settings"),
    path("api/workspace/ai-settings/preview/", w.ai_route_preview, name="workspace_ai_route_preview"),
    path("api/workspace/usage/", w.workspace_usage, name="workspace_usage"),
    path("api/workspace/documents/reindex/", w.documents_reindex, name="workspace_documents_reindex"),
    path("api/workspace/documents/<int:document_id>/versions/", w.document_versions, name="workspace_document_versions"),
    path("api/workspace/documents/<int:document_id>/versions/<int:number>/file/", w.document_version_file, name="workspace_document_version_file"),
    path("api/workspace/documents/<int:document_id>/shares/", w.document_shares, name="workspace_document_shares"),
    path("api/workspace/documents/<int:document_id>/shares/<int:share_id>/", w.document_share_revoke, name="workspace_document_share_revoke"),
    path("api/workspace/shared/", w.shared_with_me, name="workspace_shared"),
    path("api/workspace/shared/<int:document_id>/file/", w.shared_file, name="workspace_shared_file"),
    path("api/workspace/documents/<int:document_id>/reindex/", w.document_reindex, name="workspace_document_reindex"),
    path("api/workspace/documents/", w.documents, name="workspace_documents"),
    path("api/workspace/documents/<int:document_id>/", w.document_detail, name="workspace_document_detail"),
    path("api/workspace/documents/<int:document_id>/file/", w.document_file, name="workspace_document_file"),
    path("api/workspace/models/", w.models_list, name="workspace_models"),
    path("api/workspace/chats/", w.chat_threads, name="workspace_chats"),
    path("api/workspace/chats/<int:thread_id>/", w.chat_thread_detail, name="workspace_chat_detail"),
    path("api/workspace/chats/<int:thread_id>/messages/", w.chat_messages, name="workspace_chat_messages"),
    path("api/workspace/chats/<int:thread_id>/messages/stream/", w.chat_messages_stream, name="workspace_chat_stream"),
    path("api/workspace/chats/<int:thread_id>/messages/<int:message_id>/rating/", w.chat_message_rating, name="workspace_chat_rating"),
    path("api/workspace/rooms/", w.team_rooms, name="workspace_rooms"),
    path("api/workspace/rooms/<int:room_id>/", w.team_room_detail, name="workspace_room_detail"),
    path("api/workspace/rooms/<int:room_id>/messages/", w.team_messages, name="workspace_room_messages"),
    path("api/workspace/rooms/unread/", w.team_unread, name="workspace_rooms_unread"),
    path("api/workspace/rooms/<int:room_id>/typing/", w.team_typing, name="workspace_room_typing"),
    path("api/workspace/rooms/<int:room_id>/messages/<int:message_id>/", w.team_message_edit, name="workspace_room_message_edit"),
    path("api/workspace/departments/", w.departments, name="workspace_departments"),
    path("api/workspace/departments/<int:department_id>/", w.department_detail, name="workspace_department_detail"),
    path("api/workspace/members/", w.members, name="workspace_members"),
    path("api/workspace/members/<int:member_id>/", w.member_detail, name="workspace_member_detail"),
    path("api/workspace/roles/", w.roles, name="workspace_roles"),
    path("api/workspace/roles/<int:role_id>/", w.role_detail, name="workspace_role_detail"),
    path("api/workspace/notes/", w.notes, name="workspace_notes"),
    path("api/workspace/notes/<int:note_id>/", w.note_detail, name="workspace_note_detail"),
    path("api/workspace/announcements/", w.announcements, name="workspace_announcements"),
    path("api/workspace/announcements/<int:announcement_id>/", w.announcement_detail, name="workspace_announcement_detail"),
    path("api/workspace/forms/templates/", w.form_templates, name="workspace_form_templates"),
    path("api/workspace/forms/generate/", w.form_generate, name="workspace_form_generate"),
    path("api/workspace/forms/docx/", w.form_docx, name="workspace_form_docx"),
    path("api/workspace/forms/custom/", w.form_custom, name="workspace_form_custom"),
    path("api/workspace/forms/custom/<int:template_id>/", w.form_custom_detail, name="workspace_form_custom_detail"),
    path("api/workspace/forms/letterhead/", w.form_letterhead, name="workspace_form_letterhead"),
    path("api/workspace/attendance/", w.attendance, name="workspace_attendance"),
    path("api/workspace/attendance/evaluate/", w.attendance_evaluate, name="workspace_attendance_evaluate"),
    path("api/workspace/attendance/qr/", w.attendance_qr, name="workspace_attendance_qr"),
    path("api/workspace/attendance/check-<str:action>/", w.attendance_check, name="workspace_attendance_check"),
    path("api/workspace/account/", w.account, name="workspace_account"),
    path("api/workspace/account/export/", w.account_export, name="workspace_account_export"),
    path("api/workspace/audit/", w.audit_list, name="workspace_audit"),
    path("api/workspace/activity/", w.my_activity, name="workspace_my_activity"),
    path("api/workspace/audit/export/", w.audit_export, name="workspace_audit_export"),
    path("api/workspace/audit/summary/", w.audit_summary, name="workspace_audit_summary"),
    path("api/workspace/audit/users/<int:member_id>/", w.audit_user_history, name="workspace_audit_user"),
    path("api/workspace/audit/verify/", w.audit_verify, name="workspace_audit_verify"),
    path("admin/", admin.site.urls),
]
