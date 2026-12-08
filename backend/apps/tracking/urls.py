"""Routes de consultation."""

from django.urls import path

from apps.tracking.views import (
    AircraftViewSet,
    HeatmapStatisticsView,
    PassageViewSet,
    ProfileStatisticsView,
    SitePassagesView,
    SiteStatisticsView,
    SiteTracksView,
    TimelineStatisticsView,
)

passage_list = PassageViewSet.as_view({"get": "list"})
passage_detail = PassageViewSet.as_view({"get": "retrieve"})
passage_positions = PassageViewSet.as_view({"get": "positions"})

aircraft_list = AircraftViewSet.as_view({"get": "list"})
aircraft_detail = AircraftViewSet.as_view({"get": "retrieve"})
aircraft_passages = AircraftViewSet.as_view({"get": "passages"})

urlpatterns = [
    path("passages/", passage_list, name="passage-list"),
    path("passages/<int:pk>/", passage_detail, name="passage-detail"),
    path("passages/<int:pk>/positions/", passage_positions, name="passage-positions"),
    path("aircraft/", aircraft_list, name="aircraft-list"),
    path("aircraft/<str:icao24>/", aircraft_detail, name="aircraft-detail"),
    path("aircraft/<str:icao24>/passages/", aircraft_passages, name="aircraft-passages"),
    path("sites/<int:site_id>/passages/", SitePassagesView.as_view(), name="site-passages"),
    path("sites/<int:site_id>/statistics/", SiteStatisticsView.as_view(), name="site-statistics"),
    path("sites/<int:site_id>/tracks/", SiteTracksView.as_view(), name="site-tracks"),
    path("statistics/timeline/", TimelineStatisticsView.as_view(), name="statistics-timeline"),
    path("statistics/profile/", ProfileStatisticsView.as_view(), name="statistics-profile"),
    path("statistics/heatmap/", HeatmapStatisticsView.as_view(), name="statistics-heatmap"),
]
