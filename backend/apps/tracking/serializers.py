"""Serializers des passages, positions et aéronefs."""

from __future__ import annotations

from rest_framework import serializers

from apps.sites.models import Site
from apps.tracking import statistics, tracks
from apps.tracking.aircraft_metadata import infer_classes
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


class AircraftDetailSerializer(AircraftSerializer):
    """Fiche d'un aéronef : ajoute sa catégorie. Réservé au détail (une requête de plus)."""

    category = serializers.SerializerMethodField()

    class Meta(AircraftSerializer.Meta):
        fields = (*AircraftSerializer.Meta.fields, "category")

    def get_category(self, aircraft: Aircraft) -> dict[str, str | bool]:
        icao_class = aircraft.icao_aircraft_class
        inferred = False
        if not icao_class:
            icao_class = infer_classes([aircraft.aircraft_type]).get(aircraft.aircraft_type, "")
            inferred = bool(icao_class)
        category = statistics.classify_aircraft(icao_class)
        return {
            "key": category.value,
            "label": statistics.CATEGORY_LABELS[category],
            "inferred": inferred,
        }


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


class StatisticsQuerySerializer(serializers.Serializer):
    """Paramètres communs des statistiques : période en jours locaux et site."""

    date_from = serializers.DateField()
    date_to = serializers.DateField()
    site = serializers.PrimaryKeyRelatedField(queryset=Site.objects.all(), required=False)

    def validate(self, attrs: dict) -> dict:
        if attrs["date_from"] > attrs["date_to"]:
            raise serializers.ValidationError(
                {"date_to": "La date de fin doit être postérieure à la date de début."}
            )
        if (attrs["date_to"] - attrs["date_from"]).days + 1 > statistics.MAX_PERIOD_DAYS:
            raise serializers.ValidationError(
                {
                    "date_from": (
                        f"La période ne peut pas dépasser {statistics.MAX_PERIOD_DAYS} jours."
                    )
                }
            )
        return attrs

    def to_query(self) -> statistics.StatisticsQuery:
        data = self.validated_data
        return statistics.StatisticsQuery(
            date_from=data["date_from"], date_to=data["date_to"], site=data.get("site")
        )


class TimelineQuerySerializer(StatisticsQuerySerializer):
    granularity = serializers.ChoiceField(choices=[item.value for item in statistics.Granularity])

    def validate(self, attrs: dict) -> dict:
        attrs = super().validate(attrs)
        granularity = statistics.Granularity(attrs["granularity"])
        buckets = statistics.count_buckets(attrs["date_from"], attrs["date_to"], granularity)
        if buckets > statistics.MAX_BUCKETS:
            raise serializers.ValidationError(
                {
                    "granularity": (
                        f"Période trop longue pour cette granularité ({buckets} tranches, "
                        f"{statistics.MAX_BUCKETS} au maximum)."
                    )
                }
            )
        return attrs


class ProfileQuerySerializer(StatisticsQuerySerializer):
    period = serializers.ChoiceField(choices=[item.value for item in statistics.ProfilePeriod])


class TracksQuerySerializer(serializers.Serializer):
    """Période (jours locaux, bornes incluses) des trajectoires d'un site."""

    date_from = serializers.DateField()
    date_to = serializers.DateField()

    def validate(self, attrs: dict) -> dict:
        if attrs["date_from"] > attrs["date_to"]:
            raise serializers.ValidationError(
                {"date_to": "La date de fin doit être postérieure à la date de début."}
            )
        if (attrs["date_to"] - attrs["date_from"]).days + 1 > tracks.MAX_TRACK_PERIOD_DAYS:
            raise serializers.ValidationError(
                {
                    "date_from": (
                        f"La période ne peut pas dépasser {tracks.MAX_TRACK_PERIOD_DAYS} jours."
                    )
                }
            )
        return attrs


PASSAGE_ORDERINGS = (
    "started_at",
    "-started_at",
    "ended_at",
    "-ended_at",
    "min_distance_m",
    "-min_distance_m",
)


class PassageFilterSerializer(serializers.Serializer):
    """Filtres de la liste des passages : une valeur invalide donne un ``400``."""

    site = serializers.IntegerField(required=False, min_value=1)
    icao24 = serializers.CharField(required=False, max_length=6)
    callsign = serializers.CharField(required=False, max_length=8)
    status = serializers.ChoiceField(
        required=False, choices=[choice for choice, _ in Passage.STATUS_CHOICES]
    )
    date_from = serializers.DateField(required=False)
    date_to = serializers.DateField(required=False)
    # Heure locale du début de passage, comme les tranches des statistiques.
    hour = serializers.IntegerField(required=False, min_value=0, max_value=23)
    min_altitude = serializers.FloatField(required=False)
    max_altitude = serializers.FloatField(required=False)
    min_duration = serializers.IntegerField(required=False, min_value=0)
    ordering = serializers.ChoiceField(
        required=False, choices=PASSAGE_ORDERINGS, default="-started_at"
    )

    def to_internal_value(self, data):
        # Le statut est accepté sans tenir compte de la casse, comme auparavant.
        if hasattr(data, "copy") and data.get("status"):
            data = data.copy()
            data["status"] = data["status"].upper()
        return super().to_internal_value(data)

    def validate(self, attrs: dict) -> dict:
        if (
            attrs.get("date_from")
            and attrs.get("date_to")
            and attrs["date_from"] > attrs["date_to"]
        ):
            raise serializers.ValidationError(
                {"date_to": "La date de fin doit être postérieure à la date de début."}
            )
        return attrs
