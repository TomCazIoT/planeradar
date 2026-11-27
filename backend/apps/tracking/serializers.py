"""Serializers des passages, positions et aéronefs."""

from __future__ import annotations

from rest_framework import serializers

from apps.tracking.models import Aircraft, Passage, Position


class AircraftSerializer(serializers.ModelSerializer):
    class Meta:
        model = Aircraft
        fields = (
            "id",
            "icao24",
            "callsign",
            "registration",
            "manufacturer",
            "model",
            "aircraft_type",
            "created_at",
            "updated_at",
        )


class PositionSerializer(serializers.ModelSerializer):
    latitude = serializers.FloatField(source="position.y", read_only=True)
    longitude = serializers.FloatField(source="position.x", read_only=True)

    class Meta:
        model = Position
        fields = (
            "id",
            "observed_at",
            "latitude",
            "longitude",
            "altitude_baro_m",
            "altitude_geo_m",
            "velocity_mps",
            "heading_deg",
            "vertical_rate_mps",
            "is_interpolated",
        )


class PassageSerializer(serializers.ModelSerializer):
    site_id = serializers.IntegerField(source="site.id", read_only=True)
    site_name = serializers.CharField(source="site.name", read_only=True)
    icao24 = serializers.CharField(source="aircraft.icao24", read_only=True)
    callsign = serializers.CharField(source="aircraft.callsign", read_only=True)
    aircraft_manufacturer = serializers.CharField(source="aircraft.manufacturer", read_only=True)
    aircraft_model = serializers.CharField(source="aircraft.model", read_only=True)
    aircraft_type = serializers.CharField(source="aircraft.aircraft_type", read_only=True)
    aircraft_registration = serializers.CharField(source="aircraft.registration", read_only=True)
    duration_seconds = serializers.SerializerMethodField()

    class Meta:
        model = Passage
        fields = (
            "id",
            "site_id",
            "site_name",
            "icao24",
            "callsign",
            "aircraft_manufacturer",
            "aircraft_model",
            "aircraft_type",
            "aircraft_registration",
            "started_at",
            "ended_at",
            "status",
            "entry_time_estimated",
            "exit_time_estimated",
            "min_distance_m",
            "min_altitude_m",
            "max_altitude_m",
            "avg_velocity_mps",
            "entry_heading",
            "exit_heading",
            "position_count",
            "duration_seconds",
            "created_at",
            "updated_at",
        )

    def get_duration_seconds(self, obj: Passage) -> int | None:
        if obj.ended_at is None:
            return None
        return int((obj.ended_at - obj.started_at).total_seconds())


class OpenPassageSerializer(PassageSerializer):
    latest_position = serializers.SerializerMethodField()

    class Meta(PassageSerializer.Meta):
        fields = PassageSerializer.Meta.fields + ("latest_position",)

    def get_latest_position(self, obj: Passage) -> dict | None:
        positions = getattr(obj, "latest_positions", [])
        if not positions:
            return None
        return PositionSerializer(positions[0]).data


class PassageDetailSerializer(PassageSerializer):
    positions = PositionSerializer(many=True, read_only=True)

    class Meta(PassageSerializer.Meta):
        fields = PassageSerializer.Meta.fields + ("positions",)
