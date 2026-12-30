from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("players", "0002_player"),
    ]

    operations = [
        migrations.AlterField(
            model_name="player",
            name="email",
            field=models.CharField(blank=True, default="", max_length=254),
        ),
        migrations.AlterField(
            model_name="player",
            name="username",
            field=models.CharField(blank=True, default="", max_length=32),
        ),
        migrations.AlterField(
            model_name="player",
            name="sec",
            field=models.CharField(blank=True, max_length=100, null=True, unique=True),
        ),
    ]
