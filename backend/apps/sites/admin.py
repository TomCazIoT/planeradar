"""Administration des sites."""

from django.contrib import admin

from apps.sites.models import Site


@admin.register(Site)
class SiteAdmin(admin.ModelAdmin):
    list_display = ("name", "radius_m", "is_active", "archived_at", "created_at")
    list_filter = ("is_active", "archived_at")
    search_fields = ("name", "address")
    readonly_fields = ("created_at", "updated_at")
