import json
from django.shortcuts import render, redirect
from django.contrib import messages
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from .forms import SuggestionForm
from .models import Suggestion, Station, Club, RollingStock, Match, RailPlan, LeagueEntry, ServiceType, Region

# Declarative schema for rail plan controls (drives the UI planner dynamically)
PLAN_SCHEMA = {
    "version": 1,
    "fields": [
        {
            "name": "extra",
            "label": "Extra Units",
            "type": "range",
            "min": 0,
            "max": 5,
            "step": 1,
            "default": 1,
            "help": "Additional consists allocated to this service"
        },
        {
            "name": "trainType",
            "label": "Train Type",
            "type": "select",
            "options": [
                {"value": "100", "label": "Express (100)"},
                {"value": "101", "label": "InterCity (101)"},
                {"value": "102", "label": "Regional (102)"},
                {"value": "103", "label": "Stopping (103)"},
            ],
            "default": "101",
            "help": "Type of rolling stock - affects capacity, speed, reliability"
        },
        {
            "name": "cars",
            "label": "Cars",
            "type": "number",
            "min": 4,
            "max": 16,
            "step": 1,
            "default": 8,
            "help": "Consist length in cars"
        },
        {
            "name": "crowd_control",
            "label": "Crowd Control",
            "type": "range",
            "min": 0,
            "max": 5,
            "step": 1,
            "default": 0,
            "help": "Staff / barriers to reduce station congestion"
        },
        {
            "name": "platform_priority",
            "label": "Platform Priority",
            "type": "range",
            "min": 0,
            "max": 5,
            "step": 1,
            "default": 0,
            "help": "Extra platforms / staff allocation at station"
        },
    ]
}
from .sim_helper import (
    sim_match_with_rail, get_current_round_matches, record_results_for_round,
    SEASON_ID, get_conn
)
from league_app.engine import standings as engine_standings, matches_df as engine_matches_df, ratings_snapshot

def game_landing(request):
    """Landing page: Play Online or Download App choice."""
    return render(request, "core/game_landing.html")

def _build_game_context(request, initial_screen="dashboard"):
    """Shared context builder for /play/ and sub sections. Ensures full data for the game UI."""
    stations = list(Station.objects.all())
    stock = list(RollingStock.objects.all())
    all_clubs = list(Club.objects.all().select_related('home_station'))
    all_regions = sorted(set(c.region for c in all_clubs if c.region))

    # Pull live state: fixtures from footy engine (for schedule/sim), standings from Django
    conn = get_conn()
    fixtures, stage, rnd = get_current_round_matches(SEASON_ID)
    current_standings = [
        {
            'Team': le.club.name,
            'P': le.played,
            'W': le.won,
            'D': le.drawn,
            'L': le.lost,
            'GD': (le.gf - le.ga),
            'Pts': le.points,
        }
        for le in LeagueEntry.objects.filter(season='2026-27').select_related('club')
    ] or engine_standings(conn, SEASON_ID).to_dict("records")
    if not current_standings:
        current_standings = [
            {"Team": "Northhaven Mariners", "P": 0, "W": 0, "D": 0, "L": 0, "GD": 0, "Pts": 0},
            {"Team": "Leograd Assembly", "P": 0, "W": 0, "D": 0, "L": 0, "GD": 0, "Pts": 0},
            {"Team": "Greenfold Forest", "P": 0, "W": 0, "D": 0, "L": 0, "GD": 0, "Pts": 0},
            {"Team": "Southwatch Forge", "P": 0, "W": 0, "D": 0, "L": 0, "GD": 0, "Pts": 0},
            {"Team": "Frostmere Lights", "P": 0, "W": 0, "D": 0, "L": 0, "GD": 0, "Pts": 0},
        ]
    # ensure json always has data for the UI
    import json as _json_for_stand
    if not current_standings:
        current_standings = [{"Team": "Northhaven Mariners", "P":0,"W":0,"D":0,"L":0,"GD":0,"Pts":0}]  # safety
    standings_json = _json_for_stand.dumps(current_standings)

    # Enrich fixtures with a bit more for UI (from Django Club model)
    club_map = {c.name: c for c in Club.objects.all()}
    station_map = {s.key: s.name for s in Station.objects.all()}
    for f in fixtures:
        f["kickoff"] = "15:00"
        f["expected_fans"] = 11000 if "Leograd" not in f["home"] else 16500
        club = club_map.get(f["home"])
        if club:
            f["region"] = club.region
            f["identity"] = club.identity
            f["home_advantage"] = club.home_advantage
        f["station_name"] = station_map.get(f.get("station", ""), f.get("station", ""))

    import json as _json
    # Enrich with Leo's original data: ALWAYS 31 stations from train intro docs (mainline_core) + yaml
    route_order = [
        "leoland_central", "leoland_west", "gatesford", "leoland_city_airport", "kn_berta",
        "leoland_bridge", "bridgeford", "moorstone", "seven_ways", "killington", "wethersfield",
        "woop", "proton", "hamilton", "darnton", "yarnton_by_darnton", "littledale", "peverley",
        "overton", "everly", "glorious_knight", "newcombe", "crookhorn", "exford", "langstone",
        "jernton", "wolldon", "tact_airfield", "grey_hill", "tact_east", "tact_central"
    ]
    station_lookup = {s.key: s for s in stations}
    full_stations = []
    for key in route_order:
        s = station_lookup.get(key)
        full_stations.append({
            "key": key,
            "name": (s.name if s else key.replace('_', ' ').title()),
            "platforms": (s.platforms if s and s.platforms else (25 if key=='leoland_central' else 20 if key=='tact_central' else 4)),
            "pax_per_year_m": (s.pax_per_year_m if s and s.pax_per_year_m else (275 if key=='leoland_central' else 200 if key=='tact_central' else 120 if 'airport' in key else 85 if key=='seven_ways' else 30)),
            "depot_tier": (s.depot_tier if s and s.depot_tier else ('major' if key in ('leoland_central','leoland_west','tact_central') else 'large' if key in ('leoland_city_airport','tact_east','seven_ways') else 'medium')),
            "notes": (s.notes if s else ''),
        })
    full_clubs = [
        {
            "name": c.name,
            "city": c.home_city,
            "region": c.region,
            "identity": c.identity,
            "home_station": c.home_station.key if c.home_station else None,
            "region_obj": c.region_obj.name if c.region_obj else c.region,
        }
        for c in all_clubs
    ]
    full_regions = [
        {
            "key": r.key,
            "name": r.name,
            "capital": r.capital,
            "identity": r.identity,
            "club_anchor": r.club_anchor.name if r.club_anchor else None,
            "trust": r.trust_tendency,
            "economic": r.economic_pressure,
        }
        for r in Region.objects.all()
    ]
    context = {
        "season_id": SEASON_ID,
        "current_round": rnd or 1,
        "fixtures_json": _json.dumps(fixtures),
        "standings_json": _json.dumps(current_standings),
        "station_names_json": _json.dumps({s.key: s.name for s in Station.objects.all()}),
        "stations": stations,
        "stock_classes": stock,
        "all_clubs": all_clubs,
        "all_regions": all_regions,
        "club_station_map": {c.name: (c.home_station.key if c.home_station else 'leoland_central') for c in Club.objects.all()},
        "station_names": {s.key: s.name for s in Station.objects.all()},
        "user_email": request.META.get("HTTP_CF_ACCESS_AUTHENTICATED_USER_EMAIL", "leo@leoland"),
        "mission": "Season Mission: As acting Network Manager, deliver fans to every National Division home match. Maximize total rail success (fans delivered + on-time ops) while the league stays competitive. At season end your ops rating = fans moved + league position bonus.",
        "initial_screen": initial_screen,
        # Enriched Leo original data
        "full_stations_json": _json.dumps(full_stations),
        "full_clubs_json": _json.dumps(full_clubs),
        "full_regions_json": _json.dumps(full_regions),
        "route_order_json": _json.dumps(route_order),
    }
    return {
        **context,
        "fixtures_json": context["fixtures_json"],
        "standings_json": standings_json,
        "fixtures": fixtures,
        "standings": current_standings,
    }

def game(request):
    """Main playable game at /play/ . Leoland worldbuild integrated."""
    ctx = _build_game_context(request, "dashboard")
    return render(request, "core/matchday_ops.html", ctx)

def rolling_stock(request):
    ctx = _build_game_context(request, "trains")
    ctx["title"] = "Rolling Stock"
    return render(request, "core/matchday_ops.html", ctx)

def stations_page(request):
    ctx = _build_game_context(request, "stations")
    ctx["title"] = "Stations"
    return render(request, "core/matchday_ops.html", ctx)

def towns_page(request):
    ctx = _build_game_context(request, "towns")
    ctx["title"] = "Towns"
    return render(request, "core/matchday_ops.html", ctx)

def clubs_page(request):
    ctx = _build_game_context(request, "clubs")
    ctx["title"] = "Clubs"
    return render(request, "core/matchday_ops.html", ctx)

def map_view(request):
    ctx = _build_game_context(request, "map")
    ctx["title"] = "3D Map"
    return render(request, "core/matchday_ops.html", ctx)

def readme_page(request):
    ctx = _build_game_context(request, "readme")
    ctx["title"] = "README"
    return render(request, "core/matchday_ops.html", ctx)

def login_as(request):
    if request.method == 'POST':
        email = request.POST.get('email', 'jon@jon-trading.com')
        return redirect(f'/play/?as_user={email}')
    return render(request, 'core/login_as.html')


@csrf_exempt
def matchday_state(request):
    """JSON: current footy season round fixtures + standings + ratings snapshot."""
    conn = get_conn()
    fixtures, stage, rnd = get_current_round_matches(SEASON_ID)
    stand = [
        {
            'Team': le.club.name,
            'P': le.played,
            'W': le.won,
            'D': le.drawn,
            'L': le.lost,
            'GD': (le.gf - le.ga),
            'Pts': le.points,
        }
        for le in LeagueEntry.objects.filter(season='2026-27').select_related('club')
    ] or engine_standings(conn, SEASON_ID).to_dict("records")
    rats = ratings_snapshot(conn, SEASON_ID).to_dict("records")
    current_plans = {
        p.station.key: {
            'extra_units': p.extra_units,
            'stock_class': p.stock_class,
            'cars': p.cars,
            'crowd_control': p.crowd_control,
            'platform_priority': p.platform_priority,
            'fans_delivered': p.fans_delivered,
        }
        for p in RailPlan.objects.filter(season='2026-27', round=rnd or 1)
    }
    return JsonResponse({
        "season_id": SEASON_ID,
        "current_round": rnd,
        "fixtures": fixtures,
        "standings": stand,
        "ratings": rats,
        "current_plans": current_plans,
    })


@csrf_exempt
def matchday_execute(request):
    """POST: execute current round.
    Accepts:
      - results: json list of {match_id, home_goals, away_goals}  (manual decide)
      - or use_sim=1 to let engine sim with rail
      - rail_plan: summary of success per station e.g. {"leoland_central": 0.7, "seven_ways": 0.4}
    Records to footy engine DB, returns played summaries + new standings.
    """
    if request.method != "POST":
        return JsonResponse({"error": "POST only"}, status=405)

    try:
        data = json.loads(request.body.decode("utf-8")) if request.body else request.POST
    except Exception:
        data = request.POST

    use_sim = str(data.get("use_sim", "0")) in ("1", "true", "True")
    rail_plan = data.get("rail_plan", {}) or {}
    if isinstance(rail_plan, str):
        try:
            rail_plan = json.loads(rail_plan)
        except:
            rail_plan = {}

    fixtures, stage, rnd = get_current_round_matches(SEASON_ID)
    if not fixtures:
        return JsonResponse({"error": "No unplayed matches in current round"}, status=400)

    results = []
    rail_impacts = {s: float(v) for s, v in rail_plan.items()}

    if use_sim:
        for f in fixtures:
            rb = rail_impacts.get(f["station"], 0.0)
            hg, ag, hxg, axg = sim_match_with_rail(f["home"], f["away"], rail_bonus=rb)
            results.append({
                "match_id": f["match_id"],
                "home_goals": hg,
                "away_goals": ag,
                "home_xg": hxg,
                "away_xg": axg,
            })
    else:
        # manual results provided
        incoming = data.get("results", [])
        if isinstance(incoming, str):
            try:
                incoming = json.loads(incoming)
            except:
                incoming = []
        id_to_res = {int(r["match_id"]): r for r in incoming}
        for f in fixtures:
            res = id_to_res.get(f["match_id"], {})
            hg = int(res.get("home_goals", 1))
            ag = int(res.get("away_goals", 1))
            results.append({
                "match_id": f["match_id"],
                "home_goals": hg,
                "away_goals": ag,
            })

    summaries, new_standings = record_results_for_round(SEASON_ID, stage, rnd, results, rail_impacts)

    # Persist results and rail plans to Django models properly
    for s in summaries:
        home_club = Club.objects.filter(name=s['home']).first()
        away_club = Club.objects.filter(name=s['away']).first()
        if home_club and away_club:
            hg, ag = 0, 0
            if 'score' in s and '-' in str(s['score']):
                try:
                    hg, ag = map(int, str(s['score']).split('-'))
                except:
                    pass
            m, _ = Match.objects.update_or_create(
                season='2026-27',
                round=rnd,
                home=home_club,
                away=away_club,
                defaults={
                    'home_goals': hg,
                    'away_goals': ag,
                    'rail_success': float(rail_impacts.get(s.get('station') or s.get('home', ''), 0.0)),
                    'played': True,
                }
            )
    # Save rail plans
    for st, bonus in rail_impacts.items():
        station = Station.objects.filter(key=st).first()
        if station:
            RailPlan.objects.update_or_create(
                season='2026-27',
                round=rnd,
                station=station,
                defaults={
                    'extra_units': int(bonus * 5),  # rough
                    'fans_delivered': int(bonus * 1200),
                }
            )
    # Update Django league entries from new standings
    for row in new_standings.to_dict('records'):
        club = Club.objects.filter(name=row.get('Team') or row.get('name')).first()
        if club:
            LeagueEntry.objects.update_or_create(
                club=club, season='2026-27',
                defaults={
                    'played': row.get('P', 0),
                    'won': row.get('W', 0),
                    'drawn': row.get('D', 0),
                    'lost': row.get('L', 0),
                    'gf': row.get('GF', 0),
                    'ga': row.get('GA', 0),
                    'points': row.get('Pts', 0),
                }
            )

    return JsonResponse({
        "ok": True,
        "round": rnd,
        "played": summaries,
        "standings": new_standings.to_dict("records"),
        "rail_impacts": rail_impacts,
    })

def suggest(request):
    """Simple, clean form for submitting improvement notes.
    Protected by Cloudflare Access (email header used for submitted_by).
    """
    email = (
        request.META.get('HTTP_CF_ACCESS_AUTHENTICATED_USER_EMAIL')
        or getattr(request.user, 'email', None)
        or 'unknown@leoland'
    )

    if request.method == 'POST':
        form = SuggestionForm(request.POST)
        if form.is_valid():
            suggestion = form.save(commit=False)
            suggestion.submitted_by = email
            suggestion.save()
            messages.success(request, "Thanks! Your note has been saved. We'll review it in the admin.")
            return redirect('suggest_thanks')
    else:
        form = SuggestionForm()

    return render(request, 'core/suggest.html', {
        'form': form,
        'user_email': email,
    })

def suggest_thanks(request):
    return render(request, 'core/thanks.html', {})


def sim_football_result(request):
    """API: given home/away and optional rail_success (0-1), return realistic score using footy engine + live ratings."""
    if request.method != 'POST':
        return JsonResponse({'error': 'POST only'}, status=405)
    home = request.POST.get('home', '')
    away = request.POST.get('away', '')
    rail = float(request.POST.get('rail_success', 0.5))
    try:
        hg, ag, _, _ = sim_match_with_rail(home, away, rail_bonus=rail)
        return JsonResponse({'home_goals': hg, 'away_goals': ag})
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=400)


@csrf_exempt
def dry_run_plan(request):
    """Dry run: calculate expected outcome from plan without random events. Shows theoretical viability."""
    if request.method != 'POST':
        return JsonResponse({'error': 'POST only'}, status=405)
    try:
        data = json.loads(request.body) if request.body else {}
    except:
        data = {}
    plan = data.get('plan', {})
    fixtures = data.get('fixtures', [])
    total_fans = 0
    reliability = 0.9
    happiness = 0.8
    for fx in fixtures:
        st = fx.get('station', '')
        p = plan.get(st, {})
        bonus = p.get('bonus', 0.3) if isinstance(p, dict) else p
        cc = p.get('crowd_control', 0) if isinstance(p, dict) else 0
        pp = p.get('platform_priority', 0) if isinstance(p, dict) else 0
        expected = fx.get('expected_fans', 10000) * (0.7 + bonus * 0.5 + cc*0.02 + pp*0.02)
        total_fans += expected
        reliability += bonus * 0.05 + cc*0.01
        happiness += (cc + pp) * 0.02 - (1 - bonus) * 0.05
    reliability = min(1.0, max(0.5, reliability))
    happiness = min(1.0, max(0.4, happiness))
    return JsonResponse({
        'expected_fans': int(total_fans),
        'on_time_pct': int(reliability * 100),
        'predicted_boost': round((reliability - 0.8) * 0.2, 2),
        'happiness': round(happiness, 2),
        'viable': reliability > 0.75 and happiness > 0.6
    })


@csrf_exempt
def live_execute_mission(request):
    """Live mission: run with random events. Returns actuals + event log. Requires adaptation."""
    if request.method != 'POST':
        return JsonResponse({'error': 'POST only'}, status=405)
    try:
        data = json.loads(request.body) if request.body else {}
    except:
        data = {}
    plan = data.get('plan', {})
    fixtures = data.get('fixtures', [])
    events = []
    total_fans = 0
    final_rail_impacts = {}
    happiness = 0.8
    import random
    for fx in fixtures:
        st = fx.get('station', '')
        p = plan.get(st, {})
        bonus = p.get('bonus', 0.3) if isinstance(p, dict) else p
        cc = p.get('crowd_control', 0) if isinstance(p, dict) else 0
        pp = p.get('platform_priority', 0) if isinstance(p, dict) else 0
        # Station-specific events from seed lore (congestion, signalling, weather)
        if random.random() < 0.4:
            event_type = random.choice(['congestion', 'signalling', 'weather', 'passenger'])
            if event_type == 'congestion':
                impact = -0.25 + cc * 0.05  # mitigated by crowd_control
                msg = f'Crowd congestion at {st} due to closed footbridge'
            elif event_type == 'signalling':
                impact = -0.2 + pp * 0.04
                msg = f'Signalling failure on line to {st}'
            elif event_type == 'weather':
                impact = -0.15
                msg = f'Bad weather delaying services to {st}'
            else:
                impact = -0.1 + (cc + pp) * 0.03
                msg = f'Unhappy passengers at {st} - delays and crowding'
            bonus += impact
            events.append({'station': st, 'msg': msg, 'impact': impact, 'type': event_type})
            happiness += impact * 0.5
        expected = fx.get('expected_fans', 10000) * (0.6 + max(0, bonus) * 0.6 + cc*0.02 + pp*0.02)
        total_fans += max(4000, int(expected))
        final_rail_impacts[st] = max(0, min(1, bonus))
        happiness += (cc + pp) * 0.02
    happiness = min(1.0, max(0.3, happiness))
    return JsonResponse({
        'events': events,
        'actual_fans': int(total_fans),
        'rail_impacts': final_rail_impacts,
        'happiness': round(happiness, 2),
        'log': [e['msg'] for e in events]
    })


def plan_schema(request):
    """Returns the declarative schema for rail plan controls.
    This drives the dynamic planner UI so it's not just hardcoded buttons/inputs.
    """
    schema = PLAN_SCHEMA.copy()
    schema['note'] = 'Apply these field controls per service/station for the current matchday.'
    return JsonResponse(schema)


@csrf_exempt
def update_plan(request):
    """Live update endpoint: UI sends partial plan changes; we save to Django DB (RailPlan)
    and return fresh computed metrics (dry-run style). Makes UI a live window into the engine.
    """
    if request.method != 'POST':
        return JsonResponse({'error': 'POST only'}, status=405)
    try:
        data = json.loads(request.body) if request.body else {}
    except:
        data = {}
    round_num = data.get('round', 1)
    station_key = data.get('station')
    changes = data.get('changes', {})

    if not station_key:
        return JsonResponse({'error': 'station required'}, status=400)

    station = Station.objects.filter(key=station_key).first()
    if not station:
        return JsonResponse({'error': 'unknown station'}, status=400)

    plan, _ = RailPlan.objects.update_or_create(
        season='2026-27',
        round=round_num,
        station=station,
        defaults=changes
    )

    # Recompute live metrics from current DB plans for this round
    plans = RailPlan.objects.filter(season='2026-27', round=round_num)
    total_fans = 0
    happiness = 0.8
    for p in plans:
        bonus = (p.extra_units or 0) * 0.2
        if p.stock_class == '100':
            bonus *= 1.4
        elif p.stock_class == '103':
            bonus *= 0.8
        bonus += (p.crowd_control or 0) * 0.02 + (p.platform_priority or 0) * 0.02
        fans = 10000 * (0.7 + bonus)
        total_fans += fans
        happiness += (p.crowd_control or 0 + p.platform_priority or 0) * 0.02

    return JsonResponse({
        'saved': True,
        'plan_id': plan.id,
        'metrics': {
            'expected_fans': int(total_fans),
            'happiness': round(min(1.0, happiness), 2),
        }
    })


def manifest(request):
    """PWA manifest so the UI can be installed as a standalone Windows web app
    (Edge/Chrome: Install Leoland Rail Ops). Runs in its own window, feels like desktop app.
    """
    return JsonResponse({
        "name": "Leoland Rail Ops",
        "short_name": "Leoland Ops",
        "start_url": "/play/",
        "display": "standalone",
        "background_color": "#0f172a",
        "theme_color": "#0f172a",
        "description": "Live interactive window into the Leoland rail + football engine. Plan trains, manage stations, run dry/live missions with events, watch happiness and results.",
        "icons": [
            {
                "src": "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'%3E%3Crect width='100' height='100' rx='12' fill='%230f172a'/%3E%3Ctext x='50' y='68' font-size='60' text-anchor='middle' fill='%2360a5fa'%3E🚂%3C/text%3E%3C/svg%3E",
                "sizes": "192x192",
                "type": "image/svg+xml"
            }
        ],
        "scope": "/"
    })
