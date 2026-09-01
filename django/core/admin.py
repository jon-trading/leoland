from django.contrib import admin
from .models import Station, RollingStock, ServiceType, Club, LeagueEntry, TimetableSlot

@admin.register(Station)
class StationAdmin(admin.ModelAdmin):
    list_display = ('name', 'key', 'platforms', 'depot_tier', 'pax_per_year_m')
    search_fields = ('name', 'key')
    list_filter = ('depot_tier',)


@admin.register(RollingStock)
class RollingStockAdmin(admin.ModelAdmin):
    list_display = ('cls', 'role', 'max_speed_kmh', 'manufacturer')
    search_fields = ('cls', 'role')


@admin.register(ServiceType)
class ServiceTypeAdmin(admin.ModelAdmin):
    list_display = ('type', 'tph', 'max_speed_kmh')
    list_filter = ('type',)


@admin.register(Club)
class ClubAdmin(admin.ModelAdmin):
    list_display = ('name', 'home_city', 'region', 'home_station')
    search_fields = ('name', 'region')


@admin.register(LeagueEntry)
class LeagueEntryAdmin(admin.ModelAdmin):
    list_display = ('club', 'season', 'points', 'played')
    list_filter = ('season',)
    ordering = ('-points',)


@admin.register(TimetableSlot)
class TimetableSlotAdmin(admin.ModelAdmin):
    list_display = ('station', 'service_type', 'hour', 'consist_size', 'day_of_week')
    list_filter = ('day_of_week', 'service_type')
    search_fields = ('station__name',)

from .models import Suggestion

@admin.register(Suggestion)
class SuggestionAdmin(admin.ModelAdmin):
    list_display = ('title', 'category', 'status', 'submitted_by', 'created_at')
    list_filter = ('category', 'status')
    search_fields = ('title', 'description', 'submitted_by', 'admin_notes')
    readonly_fields = ('created_at', 'submitted_by')
    ordering = ('-created_at',)
    list_editable = ('status',)
