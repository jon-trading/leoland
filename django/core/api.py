from rest_framework import viewsets
from .models import (
    Station, Club, Region, RollingStock, ServiceType,
    RailPlan, Match, LeagueEntry, Season, Career, Mission
)
from .serializers import (
    StationSerializer, ClubSerializer, RegionSerializer,
    RollingStockSerializer, ServiceTypeSerializer,
    RailPlanSerializer, MatchSerializer, LeagueEntrySerializer,
    SeasonSerializer, CareerSerializer, MissionSerializer
)

class StationViewSet(viewsets.ModelViewSet):
    queryset = Station.objects.all()
    serializer_class = StationSerializer

class ClubViewSet(viewsets.ModelViewSet):
    queryset = Club.objects.all()
    serializer_class = ClubSerializer

class RegionViewSet(viewsets.ModelViewSet):
    queryset = Region.objects.all()
    serializer_class = RegionSerializer

class RollingStockViewSet(viewsets.ModelViewSet):
    queryset = RollingStock.objects.all()
    serializer_class = RollingStockSerializer

class ServiceTypeViewSet(viewsets.ModelViewSet):
    queryset = ServiceType.objects.all()
    serializer_class = ServiceTypeSerializer

class RailPlanViewSet(viewsets.ModelViewSet):
    queryset = RailPlan.objects.all()
    serializer_class = RailPlanSerializer

class MatchViewSet(viewsets.ModelViewSet):
    queryset = Match.objects.all()
    serializer_class = MatchSerializer

class LeagueEntryViewSet(viewsets.ModelViewSet):
    queryset = LeagueEntry.objects.all()
    serializer_class = LeagueEntrySerializer

class SeasonViewSet(viewsets.ModelViewSet):
    queryset = Season.objects.all()
    serializer_class = SeasonSerializer

class CareerViewSet(viewsets.ModelViewSet):
    queryset = Career.objects.all()
    serializer_class = CareerSerializer

class MissionViewSet(viewsets.ModelViewSet):
    queryset = Mission.objects.all()
    serializer_class = MissionSerializer
