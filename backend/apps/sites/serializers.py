"""Serializers des sites et du géocodage."""

from typing import Any

from django.contrib.gis.geos import Point
from rest_framework import serializers

from apps.sites.models import Site


class SiteSerializer(serializers.ModelSerializer):
    """Expose les coordonnées à plat, sans exposer le type PostGIS brut."""

    latitude = serializers.FloatField(write_only=True, required=False, min_value=-90, max_value=90)
    longitude = serializers.FloatField(
        write_only=True, required=False, min_value=-180, max_value=180
    )

    class Meta:
        model = Site
        fields = (
            "id",
            "name",
            "address",
            "latitude",
            "longitude",
            "radius_m",
            "is_active",
            "archived_at",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "archived_at", "created_at", "updated_at")
        extra_kwargs = {"radius_m": {"min_value": 1}}

    def to_representation(self, instance: Site) -> dict[str, Any]:
        representation = super().to_representation(instance)
        representation["latitude"] = instance.location.y
        representation["longitude"] = instance.location.x
        return representation

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        has_latitude = "latitude" in attrs
        has_longitude = "longitude" in attrs

        if self.partial:
            if has_latitude != has_longitude:
                raise serializers.ValidationError(
                    "La latitude et la longitude doivent être fournies ensemble."
                )
            return attrs

        if not (has_latitude and has_longitude):
            raise serializers.ValidationError(
                "La latitude et la longitude sont obligatoires à la création."
            )
        return attrs

    @staticmethod
    def _extract_location(validated_data: dict[str, Any]) -> Point | None:
        latitude = validated_data.pop("latitude", None)
        longitude = validated_data.pop("longitude", None)
        if latitude is None or longitude is None:
            return None
        return Point(x=longitude, y=latitude, srid=4326)

    def create(self, validated_data: dict[str, Any]) -> Site:
        location = self._extract_location(validated_data)
        if location is None:  # protégé par validate(), garde-fou
            raise serializers.ValidationError("Coordonnées manquantes.")
        validated_data["location"] = location
        return super().create(validated_data)

    def update(self, instance: Site, validated_data: dict[str, Any]) -> Site:
        location = self._extract_location(validated_data)
        if location is not None:
            validated_data["location"] = location
        return super().update(instance, validated_data)


class GeocodingQuerySerializer(serializers.Serializer):
    """Valide une demande de géocodage."""

    query = serializers.CharField(min_length=3, max_length=200)
