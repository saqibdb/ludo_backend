from django.db import migrations


def require_empty_legacy_tables(apps, schema_editor):
    alias = schema_editor.connection.alias
    for name in ("Match", "LobbyPlayer", "Lobby"):
        if apps.get_model("players", name).objects.using(alias).exists():
            raise RuntimeError(
                "Existing lobby or match records require an explicit UUID data migration. "
                "No records have been deleted."
            )


class Migration(migrations.Migration):
    dependencies = [("players", "0007_match")]

    operations = [
        migrations.RunPython(require_empty_legacy_tables, migrations.RunPython.noop),
        migrations.DeleteModel(name="Match"),
        migrations.DeleteModel(name="LobbyPlayer"),
        migrations.DeleteModel(name="Lobby"),
    ]
