from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("players", "0003_player_optional_fields")]

    operations = [
        migrations.DeleteModel(name="PlayerProfile"),
    ]
