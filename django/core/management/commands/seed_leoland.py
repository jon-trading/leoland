import os
import yaml
from django.core.management.base import BaseCommand
from core.models import Station, RollingStock, ServiceType, Club, LeagueEntry, Region

class Command(BaseCommand):
    help = 'Seed Leoland data from YAML universe seeds'

    def handle(self, *args, **options):
        data_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '../../../../data/universe'))

        rail_path = os.path.join(data_dir, 'leoland_rail_network_v1.yaml')
        rail = {}
        mainline = {}
        if os.path.exists(rail_path):
            with open(rail_path) as f:
                rail = yaml.safe_load(f) or {}
            mainline = rail.get('rail_network', {}).get('mainline', {})
            for key, sdata in mainline.get('stations', {}).items():
                Station.objects.update_or_create(
                    key=key,
                    defaults={
                        'name': sdata.get('name', key),
                        'platforms': sdata.get('platforms', 1),
                        'pax_per_year_m': sdata.get('pax_per_year_m'),
                        'depot_tier': sdata.get('depot_tier', 'medium'),
                        'notes': str(sdata.get('notes', '')),
                    }
                )
            for key, position in mainline.get('geometry', {}).get('station_positions', {}).items():
                Station.objects.filter(key=key).update(
                    map_x=position.get('x'),
                    map_z=position.get('z'),
                    elevation_m=position.get('elev_m'),
                )
            self.stdout.write(self.style.SUCCESS('Seeded stations from rail'))

            # Regions / towns from regions seed (put in DB as Django manages)
            regions_path = os.path.join(data_dir, 'leoland_regions_seed_v1.yaml')
            if os.path.exists(regions_path):
                with open(regions_path) as f:
                    regs = yaml.safe_load(f) or {}
                for rdata in regs.get('regions', []):
                    club = None
                    anchor = rdata.get('club_anchor')
                    if anchor:
                        club = Club.objects.filter(name=anchor).first()
                    Region.objects.update_or_create(
                        key=rdata.get('key'),
                        defaults={
                            'name': rdata.get('name'),
                            'capital': rdata.get('capital', ''),
                            'identity': rdata.get('identity', ''),
                            'club_anchor': club,
                            'trust_tendency': rdata.get('trust_tendency', 50),
                            'economic_pressure': rdata.get('economic_pressure', 50),
                            'public_service_pressure': rdata.get('public_service_pressure', 50),
                            'political_temperament': rdata.get('political_temperament', ''),
                            'dominant_issue': rdata.get('dominant_issue', ''),
                            'centroid_x': (rdata.get('centroid') or {}).get('x'),
                            'centroid_z': (rdata.get('centroid') or {}).get('z'),
                            'landform': rdata.get('landform', ''),
                            'primary_elevation': rdata.get('primary_elevation', ''),
                            'area_km2_approx': rdata.get('area_km2_approx'),
                        }
                    )
                self.stdout.write(self.style.SUCCESS('Seeded regions from YAML'))

            for stock in mainline.get('rolling_stock', []):
                RollingStock.objects.update_or_create(
                    cls=str(stock.get('class', stock.get('cls', ''))),
                    defaults={
                        'role': stock.get('role', ''),
                        'max_speed_kmh': stock.get('max_speed_kmh', 0),
                        'operating_speed_kmh': stock.get('operating_speed_kmh'),
                        'manufacturer': stock.get('manufacturer', ''),
                        'typical_train_cars': stock.get('typical_train_cars', []),
                        'unit_length_cars': stock.get('unit_length_cars', []),
                    }
                )
            self.stdout.write(self.style.SUCCESS('Seeded rolling stock'))

        # Clubs from football league seed (has home_station, advantage, full lore)
        football_path = os.path.join(data_dir, 'leoland_football_league_v1.yaml')
        if os.path.exists(football_path):
            with open(football_path) as f:
                foot = yaml.safe_load(f) or {}
            clubs_data = foot.get('football_league', {}).get('national_league', {}).get('clubs', [])
            for c in clubs_data:
                name = c.get('club_name', '')
                home_key = c.get('home_station', '')
                station = None
                if home_key:
                    station = Station.objects.filter(key=home_key).first()
                region_obj = None
                reg_key = c.get('region', '').lower().replace(' ', '_')
                if reg_key:
                    region_obj = Region.objects.filter(key__icontains=reg_key).first() or Region.objects.filter(name__icontains=c.get('region','')).first()
                Club.objects.update_or_create(
                    name=name,
                    defaults={
                        'home_city': c.get('home_city', c.get('city', '')),
                        'region': c.get('region', ''),
                        'region_obj': region_obj,
                        'identity': c.get('identity', ''),
                        'home_station': station,
                        'home_advantage': c.get('home_advantage', 1.0),
                    }
                )
            self.stdout.write(self.style.SUCCESS('Seeded clubs + linked stations from football seed'))

        # Service hierarchy from rail
        if mainline:
            for svc in mainline.get('service_hierarchy', []):
                stock = RollingStock.objects.filter(cls=str(svc.get('stock_class', ''))).first()
                if stock:
                    ServiceType.objects.update_or_create(
                        type=svc.get('type', ''),
                        defaults={
                            'tph': svc.get('tph', 0),
                            'typical_formation': svc.get('typical_formation', []),
                            'max_speed_kmh': svc.get('max_speed_kmh', 0),
                            'stock_class': stock,
                            'description': svc.get('description', ''),
                        }
                    )
            self.stdout.write(self.style.SUCCESS('Seeded service types'))

        # Initial LeagueEntry for current season if clubs exist
        for club in Club.objects.all():
            LeagueEntry.objects.update_or_create(
                club=club,
                season='2026-27',
                defaults={}
            )
        self.stdout.write(self.style.SUCCESS('Seeded initial league entries'))

        self.stdout.write(self.style.SUCCESS('Seed complete (run createsuperuser + visit /admin)'))
