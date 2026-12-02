"""Routes de l'API des sites."""

from django.urls import path
from rest_framework.routers import SimpleRouter

from apps.sites.views import GeocodingSearchView, SiteViewSet

router = SimpleRouter()
router.register("sites", SiteViewSet, basename="site")

urlpatterns = [
    path("geocoding/search/", GeocodingSearchView.as_view(), name="geocoding-search"),
    *router.urls,
]
