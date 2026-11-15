"""Activa la extensión «unaccent» de PostgreSQL: las búsquedas encuentran «Ríos» escribiendo «rios»."""

from django.contrib.postgres.operations import UnaccentExtension
from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("core", "0002_texto_ayuda_sede")]
    operations = [UnaccentExtension()]
