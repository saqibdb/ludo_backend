from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("games", "0001_initial")]

    operations = [
        migrations.DeleteModel(name="Game"),
        migrations.DeleteModel(name="RoomPlayer"),
        migrations.DeleteModel(name="Room"),
    ]
