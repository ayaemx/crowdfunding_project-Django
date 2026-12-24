from django.db import migrations

FIELDS = ["phone_number", "birthdate", "facebook_profile"]


def encrypt(apps, schema_editor):
    """Reading passes old plain values through; saving writes them encrypted."""
    User = apps.get_model("users", "User")
    for user in User.objects.only("pk", *FIELDS).iterator():
        if any(getattr(user, f) for f in FIELDS):
            user.save(update_fields=FIELDS)


class Migration(migrations.Migration):
    # Its own migration: Postgres can't always change a column and its rows in one transaction.
    dependencies = [("users", "0006_encrypted_personal_fields")]
    operations = [migrations.RunPython(encrypt, migrations.RunPython.noop)]
