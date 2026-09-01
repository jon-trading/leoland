from rest_framework import serializers
from .models import (
    Station, Club, Region, RollingStock, ServiceType,
    RailPlan, Match, LeagueEntry, Season, Career, Mission
)

class StationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Station
        fields = '__all__'

class ClubSerializer(serializers.ModelSerializer):
    region_name = serializers.CharField(source='region_obj.name', read_only=True)
    class Meta:
        model = Club
        fields = ['id', 'name', 'home_city', 'region', 'region_name', 'identity', 'home_advantage', 'home_station']

class RegionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Region
        fields = '__all__'

class RollingStockSerializer(serializers.ModelSerializer):
    class Meta:
        model = RollingStock
        fields = '__all__'

class ServiceTypeSerializer(serializers.ModelSerializer):
    stock_class = serializers.StringRelatedField()
    class Meta:
        model = ServiceType
        fields = '__all__'

class RailPlanSerializer(serializers.ModelSerializer):
    station_name = serializers.CharField(source='station.name', read_only=True)
    class Meta:
        model = RailPlan
        fields = '__all__'

class MatchSerializer(serializers.ModelSerializer):
    home_name = serializers.CharField(source='home.name', read_only=True)
    away_name = serializers.CharField(source='away.name', read_only=True)
    class Meta:
        model = Match
        fields = '__all__'

class LeagueEntrySerializer(serializers.ModelSerializer):
    club_name = serializers.CharField(source='club.name', read_only=True)
    class Meta:
        model = LeagueEntry
        fields = '__all__'

class SeasonSerializer(serializers.ModelSerializer):
    class Meta:
        model = Season
        fields = '__all__'

class CareerSerializer(serializers.ModelSerializer):
    current_season_name = serializers.CharField(source='current_season.name', read_only=True)
    class Meta:
        model = Career
        fields = '__all__'

class MissionSerializer(serializers.ModelSerializer):
    season_name = serializers.CharField(source='season.name', read_only=True)
    class Meta:
        model = Mission
        fields = '__all__'
