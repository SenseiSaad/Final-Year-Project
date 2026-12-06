"""Workspaces created before plans existed keep working: an organization that already has more people or documents
than Free allows is moved to the smallest plan that fits it. Nothing is charged; the platform Owner can change it."""
from django.db import migrations

ORDER = [("free", 3, 25), ("team", 15, 1000), ("business", 75, 5000)]


def backfill(apps, schema_editor):
    Workspace = apps.get_model("workspace", "Workspace")
    Membership = apps.get_model("workspace", "Membership")
    Document = apps.get_model("workspace", "WorkspaceDocument")
    for workspace in Workspace.objects.filter(plan="free"):
        people = Membership.objects.filter(workspace=workspace, status="active").count()
        documents = Document.objects.filter(workspace=workspace).count()
        for plan, max_people, max_documents in ORDER:
            if people <= max_people and documents <= max_documents:
                break
        else:
            plan = "business"
        if plan != "free":
            Workspace.objects.filter(pk=workspace.pk).update(plan=plan)


class Migration(migrations.Migration):
    dependencies = [("workspace", "0023_plans_and_shared_cache")]
    operations = [migrations.RunPython(backfill, migrations.RunPython.noop)]
