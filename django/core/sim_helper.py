from __future__ import annotations

import numpy as np
import pandas as pd

from django.db import transaction
from django.utils import timezone

from core.models import (
    Club,
    FootballRating,
    FootballRatingHistory,
    FootballSimConfig,
    LeagueEntry,
    Match,
    Season,
)
from league_app.config import DEFAULT_CONFIG, coerce_config
from league_app.sim import Ratings, expected_xg, simulate_90_minutes, update_ratings_after_match


SEASON_NAME = "2026-27"

# Compatibility name used by the existing views/templates.
SEASON_ID = SEASON_NAME


def _season(season_id=SEASON_ID) -> Season:
    name = str(season_id)
    return Season.objects.get(name=name)


def _config(season_id=SEASON_ID) -> dict:
    season = _season(season_id)
    row = FootballSimConfig.objects.filter(season=season).first()
    return coerce_config(row.config if row else DEFAULT_CONFIG)


def get_live_ratings(season_id=SEASON_ID) -> dict[str, Ratings]:
    season = _season(season_id)
    rows = FootballRating.objects.filter(season=season).select_related("club")

    return {
        row.club.name: Ratings(
            overall=float(row.overall),
            attack=float(row.attack),
            defence=float(row.defence),
            consistency=float(row.consistency),
        )
        for row in rows
    }


def ratings_snapshot(season_id=SEASON_ID) -> pd.DataFrame:
    season = _season(season_id)
    rows = (
        FootballRating.objects
        .filter(season=season)
        .select_related("club")
        .order_by("club__name")
    )

    return pd.DataFrame([
        {
            "club_id": row.club_id,
            "club": row.club.name,
            "overall": float(row.overall),
            "attack": float(row.attack),
            "defence": float(row.defence),
            "consistency": float(row.consistency),
        }
        for row in rows
    ])


def get_club_to_station() -> dict[str, str]:
    return {
        club.name: (
            club.home_station.key
            if club.home_station
            else "leoland_central"
        )
        for club in Club.objects.select_related("home_station")
    }


def get_current_round_matches(season_id=SEASON_ID):
    """Return the next unplayed canonical PostgreSQL fixture block."""
    season_name = str(season_id)

    first = (
        Match.objects
        .filter(season=season_name, played=False)
        .order_by("round", "id")
        .first()
    )
    if first is None:
        return [], None, None

    rnd = first.round
    club_to_station = get_club_to_station()

    rows = (
        Match.objects
        .filter(season=season_name, round=rnd, played=False)
        .select_related("home", "away", "home__home_station")
        .order_by("id")
    )

    matches = [
        {
            "match_id": match.id,
            "home": match.home.name,
            "away": match.away.name,
            "station": club_to_station.get(
                match.home.name,
                "leoland_central",
            ),
        }
        for match in rows
    ]

    return matches, "Regular", rnd


def sim_match_with_rail(
    home_name,
    away_name,
    rail_bonus=0.0,
    season_id=SEASON_ID,
):
    """Simulate using PostgreSQL-owned ratings and configuration."""
    ratings = get_live_ratings(season_id)

    neutral = Ratings(
        overall=75.0,
        attack=74.0,
        defence=74.0,
        consistency=3.5,
    )

    home_r = ratings.get(home_name, neutral)
    away_r = ratings.get(away_name, neutral)
    cfg = _config(season_id)

    home_xg, away_xg = expected_xg(
        home_r,
        away_r,
        "Premier",
        cfg,
    )

    home_xg = max(
        0.2,
        home_xg * (1.0 + max(0.0, float(rail_bonus)) * 0.18),
    )

    rng = np.random.default_rng()

    home_goals, away_goals, used_home_xg, used_away_xg = (
        simulate_90_minutes(
            home_xg,
            away_xg,
            home_r.consistency,
            away_r.consistency,
            "Premier",
            cfg,
            rng,
        )
    )

    return (
        int(round(home_goals)),
        int(round(away_goals)),
        float(used_home_xg),
        float(used_away_xg),
    )


def _standings(season_name: str) -> pd.DataFrame:
    clubs = list(Club.objects.order_by("name"))

    state = {
        club.id: {
            "Team": club.name,
            "P": 0,
            "W": 0,
            "D": 0,
            "L": 0,
            "GF": 0,
            "GA": 0,
            "Pts": 0,
        }
        for club in clubs
    }

    matches = (
        Match.objects
        .filter(season=season_name, played=True)
        .select_related("home", "away")
        .order_by("round", "id")
    )

    for match in matches:
        home = state[match.home_id]
        away = state[match.away_id]

        hg = int(match.home_goals or 0)
        ag = int(match.away_goals or 0)

        home["P"] += 1
        away["P"] += 1
        home["GF"] += hg
        home["GA"] += ag
        away["GF"] += ag
        away["GA"] += hg

        if hg > ag:
            home["W"] += 1
            away["L"] += 1
            home["Pts"] += 3
        elif hg < ag:
            away["W"] += 1
            home["L"] += 1
            away["Pts"] += 3
        else:
            home["D"] += 1
            away["D"] += 1
            home["Pts"] += 1
            away["Pts"] += 1

    for club in clubs:
        row = state[club.id]
        LeagueEntry.objects.update_or_create(
            club=club,
            season=season_name,
            defaults={
                "played": row["P"],
                "won": row["W"],
                "drawn": row["D"],
                "lost": row["L"],
                "gf": row["GF"],
                "ga": row["GA"],
                "points": row["Pts"],
            },
        )

    rows = list(state.values())
    for row in rows:
        row["GD"] = row["GF"] - row["GA"]

    rows.sort(
        key=lambda row: (
            -row["Pts"],
            -row["GD"],
            -row["GF"],
            row["Team"],
        )
    )

    for pos, row in enumerate(rows, start=1):
        row["Pos"] = pos

    return pd.DataFrame(
        rows,
        columns=[
            "Pos", "Team", "P", "W", "D",
            "L", "GF", "GA", "GD", "Pts",
        ],
    )


@transaction.atomic
def record_results_for_round(
    season_id,
    stage,
    rnd,
    results,
    rail_impacts,
):
    """Persist one matchday wholly in canonical PostgreSQL."""
    season_name = str(season_id)
    season = _season(season_name)
    cfg = _config(season_name)

    played_summaries = []

    for result in results:
        match_id = int(result["match_id"])

        match = (
            Match.objects
            .select_for_update()
            .select_related("home", "away")
            .get(
                id=match_id,
                season=season_name,
                round=rnd,
                played=False,
            )
        )

        hg = int(result["home_goals"])
        ag = int(result["away_goals"])
        hxg = float(result.get("home_xg", hg * 1.1))
        axg = float(result.get("away_xg", ag * 1.1))

        home_rating = FootballRating.objects.select_for_update().get(
            season=season,
            club=match.home,
        )
        away_rating = FootballRating.objects.select_for_update().get(
            season=season,
            club=match.away,
        )

        home_before = Ratings(
            overall=float(home_rating.overall),
            attack=float(home_rating.attack),
            defence=float(home_rating.defence),
            consistency=float(home_rating.consistency),
        )
        away_before = Ratings(
            overall=float(away_rating.overall),
            attack=float(away_rating.attack),
            defence=float(away_rating.defence),
            consistency=float(away_rating.consistency),
        )

        home_after, away_after = update_ratings_after_match(
            home_before,
            away_before,
            hg,
            ag,
            hxg,
            axg,
            cfg,
        )

        station_key = (
            match.home.home_station.key
            if match.home.home_station
            else "leoland_central"
        )
        rail_success = float(rail_impacts.get(station_key, 0.0))

        match.home_goals = hg
        match.away_goals = ag
        match.home_xg = hxg
        match.away_xg = axg
        match.rail_success = rail_success
        match.played = True
        match.played_at = timezone.now()
        match.save(
            update_fields=[
                "home_goals",
                "away_goals",
                "home_xg",
                "away_xg",
                "rail_success",
                "played",
                "played_at",
            ]
        )

        for row, rating in (
            (home_rating, home_after),
            (away_rating, away_after),
        ):
            row.overall = rating.overall
            row.attack = rating.attack
            row.defence = rating.defence
            row.consistency = rating.consistency
            row.save()

            FootballRatingHistory.objects.create(
                season=season,
                match=match,
                club=row.club,
                overall=rating.overall,
                attack=rating.attack,
                defence=rating.defence,
            )

        rail_note = ""
        if rail_success > 0.1:
            rail_note = (
                f" (rail boost +{rail_success:.1f} "
                f"at {station_key})"
            )

        played_summaries.append({
            "match_id": match.id,
            "home": match.home.name,
            "away": match.away.name,
            "station": station_key,
            "score": f"{hg}-{ag}",
            "rail_note": rail_note,
        })

    standings = _standings(season_name)
    return played_summaries, standings
