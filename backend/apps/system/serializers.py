"""Serializers des réglages, de l'import et de la réinitialisation."""

from __future__ import annotations

from typing import Any

from rest_framework import serializers

from apps.system import data_admin
from apps.system.app_settings import BOUNDS
from apps.system.models import AppSettings


def _bounded(name: str, **kwargs: Any) -> serializers.IntegerField:
    bounds = BOUNDS[name]
    return serializers.IntegerField(min_value=bounds.minimum, max_value=bounds.maximum, **kwargs)


class AppSettingsSerializer(serializers.ModelSerializer):
    collection_interval_s = _bounded("collection_interval_s")
    collection_margin_m = _bounded("collection_margin_m")
    default_site_radius_m = _bounded("default_site_radius_m")
    # Vide (null) : conservation illimitée.
    position_retention_days = _bounded("position_retention_days", allow_null=True)
    unlinked_track_retention_minutes = _bounded("unlinked_track_retention_minutes")
    max_sites = _bounded("max_sites")
    updated_by = serializers.SlugRelatedField(slug_field="username", read_only=True)

    class Meta:
        model = AppSettings
        fields = (
            "collection_interval_s",
            "collection_margin_m",
            "default_site_radius_m",
            "position_retention_days",
            "unlinked_track_retention_minutes",
            "max_sites",
            "updated_at",
            "updated_by",
        )
        read_only_fields = ("updated_at", "updated_by")


class OpenSkyCredentialsSerializer(serializers.Serializer):
    """Saisie des identifiants OpenSky : les deux sont toujours exigés."""

    client_id = serializers.CharField(max_length=255)
    client_secret = serializers.CharField(max_length=255, write_only=True)


class ImportedSettingsSerializer(serializers.Serializer):
    collection_interval_s = _bounded("collection_interval_s")
    collection_margin_m = _bounded("collection_margin_m")
    default_site_radius_m = _bounded("default_site_radius_m")
    position_retention_days = _bounded("position_retention_days", allow_null=True)
    unlinked_track_retention_minutes = _bounded("unlinked_track_retention_minutes")
    # Absent des exports antérieurs : la limite actuelle est alors conservée.
    max_sites = _bounded("max_sites", required=False)


class ImportedSiteSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=120)
    address = serializers.CharField(max_length=255)
    latitude = serializers.FloatField(min_value=-90, max_value=90)
    longitude = serializers.FloatField(min_value=-180, max_value=180)
    radius_m = serializers.IntegerField(
        min_value=1, max_value=BOUNDS["default_site_radius_m"].maximum
    )
    is_active = serializers.BooleanField(default=True)
    archived = serializers.BooleanField(default=False)


class ExportFileSerializer(serializers.Serializer):
    """Contenu d'un fichier d'export AirTracker."""

    format = serializers.CharField()
    version = serializers.IntegerField()
    settings = ImportedSettingsSerializer()
    sites = ImportedSiteSerializer(many=True, max_length=500)

    def validate_format(self, value: str) -> str:
        if value != data_admin.EXPORT_FORMAT:
            raise serializers.ValidationError("Ce fichier n'est pas un export AirTracker.")
        return value

    def validate_version(self, value: int) -> int:
        if value != data_admin.EXPORT_VERSION:
            raise serializers.ValidationError(f"Version d'export non prise en charge ({value}).")
        return value

    def validate_sites(self, value: list[dict[str, Any]]) -> list[dict[str, Any]]:
        names = [site["name"].casefold() for site in value]
        duplicates = sorted({name for name in names if names.count(name) > 1})
        if duplicates:
            raise serializers.ValidationError(f"Noms de sites en double : {', '.join(duplicates)}.")
        return value


class ImportRequestSerializer(serializers.Serializer):
    data = ExportFileSerializer()
    mode = serializers.ChoiceField(choices=[data_admin.IMPORT_MERGE, data_admin.IMPORT_REPLACE])
    include_settings = serializers.BooleanField(default=True)
    include_sites = serializers.BooleanField(default=True)
    dry_run = serializers.BooleanField(default=True)

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        if not attrs["include_settings"] and not attrs["include_sites"]:
            raise serializers.ValidationError("Choisissez au moins les réglages ou les sites.")
        return attrs


class ResetRequestSerializer(serializers.Serializer):
    categories = serializers.ListField(
        child=serializers.ChoiceField(choices=data_admin.RESET_CATEGORIES),
        allow_empty=False,
    )
    confirmation = serializers.CharField()

    def validate_confirmation(self, value: str) -> str:
        if value != data_admin.RESET_CONFIRMATION:
            raise serializers.ValidationError(
                f"Saisissez « {data_admin.RESET_CONFIRMATION} » pour confirmer."
            )
        return value

    def validate_categories(self, value: list[str]) -> list[str]:
        if data_admin.RESET_SITES in value and data_admin.RESET_HISTORY not in value:
            raise serializers.ValidationError(
                "Supprimer les sites efface aussi l'historique : cochez « Historique »."
            )
        return value
