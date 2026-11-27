from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("tracking", "0003_aircraftmetadata"),
    ]

    operations = [
        migrations.AddField(
            model_name="aircraft",
            name="manufacturer",
            field=models.CharField(blank=True, max_length=128, verbose_name="constructeur"),
        ),
    ]
