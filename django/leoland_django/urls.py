"""
URL configuration for leoland_django project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.0/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from core import views as core_views
from core.api import (
    StationViewSet, ClubViewSet, RegionViewSet, RollingStockViewSet,
    ServiceTypeViewSet, RailPlanViewSet, MatchViewSet, LeagueEntryViewSet,
    SeasonViewSet, CareerViewSet, MissionViewSet
)

urlpatterns = [
    path('admin/', admin.site.urls),
    path('suggest/', core_views.suggest, name='suggest'),
    path('suggest/thanks/', core_views.suggest_thanks, name='suggest_thanks'),
    path('', core_views.game_landing, name='landing'),
    path('play/', core_views.game, name='game'),
    path('play/rolling-stock/', core_views.rolling_stock, name='rolling_stock'),
    path('play/stations/', core_views.stations_page, name='stations'),
    path('play/towns/', core_views.towns_page, name='towns'),
    path('play/clubs/', core_views.clubs_page, name='clubs'),
    path('play/map/', core_views.map_view, name='map_view'),
    path('play/readme/', core_views.readme_page, name='readme'),
    path('login/', core_views.login_as, name='login_as'),
    path('api/matchday/state/', core_views.matchday_state, name='matchday_state'),
    path('api/matchday/execute/', core_views.matchday_execute, name='matchday_execute'),
    path('api/dry-run/', core_views.dry_run_plan, name='dry_run'),
    path('api/live-mission/', core_views.live_execute_mission, name='live_mission'),
    path('api/plan-schema/', core_views.plan_schema, name='plan_schema'),
    path('api/update-plan/', core_views.update_plan, name='update_plan'),
    path('api/sim-result/', core_views.sim_football_result, name='sim_football_result'),
    path('manifest.json', core_views.manifest, name='manifest'),
]

router = DefaultRouter()
router.register(r'stations', StationViewSet)
router.register(r'clubs', ClubViewSet)
router.register(r'regions', RegionViewSet)
router.register(r'rolling-stock', RollingStockViewSet)
router.register(r'service-types', ServiceTypeViewSet)
router.register(r'rail-plans', RailPlanViewSet)
router.register(r'matches', MatchViewSet)
router.register(r'league-entries', LeagueEntryViewSet)
router.register(r'seasons', SeasonViewSet)
router.register(r'careers', CareerViewSet)
router.register(r'missions', MissionViewSet)

urlpatterns += [
    path('api/', include(router.urls)),
]
