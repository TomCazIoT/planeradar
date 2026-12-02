from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("tracking", "0004_aircraft_manufacturer"),
    ]

    operations = [
        migrations.AddField(
            model_name="aircraft",
            name="icao_aircraft_class",
            field=models.CharField(blank=True, max_length=8, verbose_name="classe ICAO"),
        ),
        migrations.AddField(
            model_name="aircraftmetadata",
            name="icao_aircraft_class",
            field=models.CharField(blank=True, max_length=8, verbose_name="classe ICAO"),
        ),
    ]
