import os
import sqlite3
import json
import numpy as np
from datetime import datetime

from league_app.db import connect
from league_app.sim import expected_xg, simulate_90_minutes
from league_app.config import DEFAULT_CONFIG, coerce_config
from league_app.engine import (
    get_season, standings as engine_standings, matches_df,
    update_ratings_after_match, _fetch_ratings, _update_ratings
)

FOOTY_DB = "/app/data/persistent/leoland_league.db"
SEASON_ID = 1  # Leoland Premier Season 1

def get_conn():
    conn = connect(FOOTY_DB)
    conn.row_factory = sqlite3.Row
    return conn

# Club name <-> footy club_id cache
_CLUB_ID_CACHE = None
def _get_club_map(conn):
    global _CLUB_ID_CACHE
    if _CLUB_ID_CACHE is None:
        _CLUB_ID_CACHE = {r["name"]: int(r["club_id"]) for r in conn.execute("SELECT club_id, name FROM clubs")}
    return _CLUB_ID_CACHE

def get_live_ratings(conn, season_id):
    """Return dict name -> ratings object from current season_ratings"""
    snap = {}
    for row in conn.execute("""
        SELECT c.name, sr.overall, sr.attack, sr.defence, sr.consistency
        FROM season_ratings sr JOIN clubs c ON sr.club_id = c.club_id
        WHERE sr.season_id = ?
    """, (season_id,)):
        r = type('R', (), {
            'overall': float(row["overall"]),
            'attack': float(row["attack"]),
            'defence': float(row["defence"]),
            'consistency': float(row["consistency"]),
        })()
        snap[row["name"]] = r
    return snap

def get_club_to_station():
    from core.models import Club
    return {c.name: (c.home_station.key if c.home_station else 'leoland_central') for c in Club.objects.all()}

def get_current_round_matches(season_id=SEASON_ID):
    """Return list of unplayed matches for the next round/block."""
    conn = get_conn()
    nxt = None
    # Find the smallest unplayed round
    row = conn.execute("""
        SELECT stage, round FROM matches
        WHERE season_id=? AND played=0
        ORDER BY round ASC, match_id ASC LIMIT 1
    """, (season_id,)).fetchone()
    if not row:
        return [], None, None
    stage, rnd = row["stage"], row["round"]
    matches = []
    club_map = {v: k for k, v in _get_club_map(conn).items()}  # id -> name
    for m in conn.execute("""
        SELECT match_id, home_id, away_id FROM matches
        WHERE season_id=? AND stage=? AND round=? AND played=0
        ORDER BY match_id
    """, (season_id, stage, rnd)):
        home_name = club_map.get(int(m["home_id"]), "Home")
        away_name = club_map.get(int(m["away_id"]), "Away")
        c2s = get_club_to_station()
        matches.append({
            "match_id": int(m["match_id"]),
            "home": home_name,
            "away": away_name,
            "station": c2s.get(home_name, "leoland_central"),
        })
    return matches, stage, rnd

def sim_match_with_rail(home_name, away_name, rail_bonus=0.0, season_id=SEASON_ID):
    """Sim using live ratings from footy DB + rail bias on home xg."""
    conn = get_conn()
    ratings = get_live_ratings(conn, season_id)
    home_r = ratings.get(home_name) or type('R', (), {"overall":75,"attack":74,"defence":74,"consistency":3.5})()
    away_r = ratings.get(away_name) or type('R', (), {"overall":75,"attack":74,"defence":74,"consistency":3.5})()
    cfg = coerce_config(DEFAULT_CONFIG)
    hx, ax = expected_xg(home_r, away_r, "Premier", cfg)
    # Rail bonus: good ops -> more fans -> slight home xg boost
    hx = max(0.2, hx * (1.0 + max(0.0, rail_bonus) * 0.18))
    rng = np.random.default_rng()
    hg, ag, hxg, axg = simulate_90_minutes(
        hx, ax, home_r.consistency, away_r.consistency, "Premier", cfg, rng
    )
    return int(round(hg)), int(round(ag)), float(hxg), float(axg)

def record_results_for_round(season_id, stage, rnd, results, rail_impacts):
    """
    results: list of dicts {match_id, home_goals, away_goals, home_xg?, away_xg?}
    rail_impacts: dict station -> bonus (used for narrative only here)
    Records into footy DB, updates ratings using engine.
    Returns list of played match summaries + new standings df.
    """
    conn = get_conn()
    played_summaries = []
    now = datetime.utcnow().isoformat() + "Z"

    for res in results:
        mid = int(res["match_id"])
        hg = int(res["home_goals"])
        ag = int(res["away_goals"])
        hxg = float(res.get("home_xg", hg * 1.1))
        axg = float(res.get("away_xg", ag * 1.1))

        # Get home/away ids
        mrow = conn.execute("SELECT home_id, away_id FROM matches WHERE match_id=?", (mid,)).fetchone()
        if not mrow:
            continue
        hid, aid = int(mrow["home_id"]), int(mrow["away_id"])

        # Record the score
        conn.execute("""
            UPDATE matches
            SET home_goals=?, away_goals=?, home_xg=?, away_xg=?, played=1, played_at=?
            WHERE match_id=?
        """, (hg, ag, hxg, axg, now, mid))

        # Update ratings using footy engine logic
        home_r = _fetch_ratings(conn, season_id, hid)
        away_r = _fetch_ratings(conn, season_id, aid)
        new_h, new_a = update_ratings_after_match(home_r, away_r, hg, ag, hxg, axg, json.loads(get_season(conn, season_id)["config_json"]))
        _update_ratings(conn, season_id, hid, new_h)
        _update_ratings(conn, season_id, aid, new_a)

        # history
        conn.executemany("""
            INSERT INTO ratings_history (season_id, match_id, club_id, overall, attack, defence, recorded_at)
            VALUES (?,?,?,?,?,?,?)
        """, [
            (season_id, mid, hid, new_h.overall, new_h.attack, new_h.defence, now),
            (season_id, mid, aid, new_a.overall, new_a.attack, new_a.defence, now),
        ])

        # Narrative
        home_name = conn.execute("SELECT name FROM clubs WHERE club_id=?", (hid,)).fetchone()["name"]
        away_name = conn.execute("SELECT name FROM clubs WHERE club_id=?", (aid,)).fetchone()["name"]
        c2s = get_club_to_station()
        station = c2s.get(home_name, "")
        rail_note = ""
        if station in rail_impacts and rail_impacts[station] > 0.1:
            rail_note = f" (rail boost +{rail_impacts[station]:.1f} at {station})"
        played_summaries.append({
            "match_id": mid,
            "home": home_name,
            "away": away_name,
            "score": f"{hg}-{ag}",
            "rail_note": rail_note,
        })

    conn.commit()

    new_standings = engine_standings(conn, season_id)
    return played_summaries, new_standings
