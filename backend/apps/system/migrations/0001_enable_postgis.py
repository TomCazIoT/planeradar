"""Active PostGIS sur la base applicative.

L'extension est nécessaire dès la phase 2 pour les champs géographiques.
La migration est idempotente et sans retour destructif.
"""

from django.db import migrations

ENABLE_POSTGIS = "CREATE EXTENSION IF NOT EXISTS postgis;"


class Migration(migrations.Migration):
    dependencies = []

    operations = [
        migrations.RunSQL(
            sql=ENABLE_POSTGIS,
            reverse_sql=migrations.RunSQL.noop,
        )
    ]
