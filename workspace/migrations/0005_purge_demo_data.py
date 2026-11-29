import os

from django.conf import settings
from django.db import migrations

ORDER = [
    "AttendanceRecord", "Note", "Announcement", "TeamMessage", "TeamRoom", "AIMessage", "AIThread",
    "DocumentChunk", "WorkspaceDocument", "AuditEvent", "DemoPersona",
]


def purge(apps, schema_editor):
    """Sign-in used to be open and every row belonged to one demo workspace. Drop that data."""
    for name in ORDER:
        apps.get_model("workspace", name).objects.all().delete()
    apps.get_model("workspace", "Department").objects.update(parent=None)
    apps.get_model("workspace", "Department").objects.all().delete()
    apps.get_model("workspace", "WorkspaceRole").objects.all().delete()
    folder = os.path.join(settings.MEDIA_ROOT, "workspace", "documents")
    if os.path.isdir(folder):
        for entry in os.listdir(folder):
            try:
                os.remove(os.path.join(folder, entry))
            except OSError:
                pass


class Migration(migrations.Migration):
    dependencies = [("workspace", "0004_profile_attendance_drafts")]
    operations = [migrations.RunPython(purge, migrations.RunPython.noop)]
