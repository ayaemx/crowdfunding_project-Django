from django.db import migrations


def backfill(apps, schema_editor):
    Project = apps.get_model("projects", "Project")
    Project.objects.filter(is_featured=True).update(featured_status="approved")


class Migration(migrations.Migration):
    dependencies = [("projects", "0010_projectupdate_project_cancel_reason_and_more")]
    operations = [migrations.RunPython(backfill, migrations.RunPython.noop)]
