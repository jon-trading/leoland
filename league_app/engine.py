from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence, Tuple
import datetime as dt
import json
import sqlite3

import numpy as np
import pandas as pd

from .config import DEFAULT_CONFIG, coerce_config, validate_config, to_pretty_json
from .schedule import round_robin_schedule
from .sim import Ratings, clamp, expected_xg, simulate_90_minutes, simulate_extra_time, simulate_penalties, update_ratings_after_match


STAGE_ORDER = {
    "Regular": 0,
    "Playoff-SF": 1,
    "Playoff-Final": 2,
}


def utc_now() -> str:
    return dt.datetime.utcnow().isoformat(timespec="seconds") + "Z"


# ----------------------------
# Config in DB
# ----------------------------
def get_active_config(conn: sqlite3.Connection) -> Dict[str, Any]:
    row = conn.execute("SELECT value FROM settings WHERE key='active_config_json';").fetchone()
    if row is None:
        cfg = coerce_config({})
        conn.execute(
            "INSERT OR REPLACE INTO settings(key, value) VALUES('active_config_json', ?);",
            (json.dumps(cfg),),
        )
        conn.commit()
        return cfg

    try:
        parsed = json.loads(row["value"])
    except Exception:
        parsed = {}
    return coerce_config(parsed)


def set_active_config(conn: sqlite3.Connection, cfg: Dict[str, Any]) -> None:
    cfg = coerce_config(cfg)
    errors = validate_config(cfg)
    if errors:
        raise ValueError("Invalid config:\n" + "\n".join(errors))
    conn.execute(
        "INSERT OR REPLACE INTO settings(key, value) VALUES('active_config_json', ?);",
        (json.dumps(cfg),),
    )
    conn.commit()


# ----------------------------
# Clubs import
# ----------------------------
def import_clubs_from_excel(conn: sqlite3.Connection, excel_path: str, sheet_name: str = "Sheet1") -> int:
    df = pd.read_excel(excel_path, sheet_name=sheet_name)
    required = {"Team Name", "Overall", "Attack", "Defence", "Consistency", "League"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"Excel is missing columns: {sorted(missing)}")

    rows = []
    for _, r in df.iterrows():
        name = str(r["Team Name"]).strip()
        if not name or name.lower() == "nan":
            continue
        rows.append(
            (
                name,
                str(r["League"]).strip(),
                float(r["Overall"]),
                float(r["Attack"]),
                float(r["Defence"]),
                float(r["Consistency"]),
            )
        )

    cur = conn.cursor()
    # Upsert pattern: INSERT OR IGNORE, then UPDATE
    cur.executemany(
        """
        INSERT OR IGNORE INTO clubs(name, base_league, base_overall, base_attack, base_defence, base_consistency)
        VALUES(?,?,?,?,?,?);
        """,
        rows,
    )
    cur.executemany(
        """
        UPDATE clubs
        SET base_league=?, base_overall=?, base_attack=?, base_defence=?, base_consistency=?
        WHERE name=?;
        """,
        [(league, ovr, atk, dfn, con, name) for (name, league, ovr, atk, dfn, con) in rows],
    )
    conn.commit()
    return len(rows)


def clubs_df(conn: sqlite3.Connection) -> pd.DataFrame:
    return pd.read_sql_query(
        """
        SELECT club_id, name, base_league, base_overall, base_attack, base_defence, base_consistency
        FROM clubs
        ORDER BY base_league, name;
        """,
        conn,
    )


# ----------------------------
# Campaigns / Seasons
# ----------------------------
def list_campaigns(conn: sqlite3.Connection) -> pd.DataFrame:
    return pd.read_sql_query(
        "SELECT campaign_id, name, created_at FROM campaigns ORDER BY campaign_id DESC;",
        conn,
    )


def campaign_membership_df(conn: sqlite3.Connection, campaign_id: int) -> pd.DataFrame:
    return pd.read_sql_query(
        """
        SELECT cm.campaign_id, cm.league, c.club_id, c.name
        FROM campaign_membership cm
        JOIN clubs c ON cm.club_id=c.club_id
        WHERE cm.campaign_id=?
        ORDER BY cm.league, c.name;
        """,
        conn,
        params=[campaign_id],
    )


def seasons_df(conn: sqlite3.Connection, campaign_id: int) -> pd.DataFrame:
    return pd.read_sql_query(
        """
        SELECT season_id, campaign_id, league, name, created_at
        FROM seasons
        WHERE campaign_id=?
        ORDER BY season_id;
        """,
        conn,
        params=[campaign_id],
    )


def create_campaign_from_imported_leagues(
    conn: sqlite3.Connection,
    *,
    name: Optional[str] = None,
    seed: Optional[int] = None,
) -> int:
    """
    Creates Campaign 1 membership using clubs.base_league and creates seasons for each league.
    """
    cfg = get_active_config(conn)
    created_at = utc_now()
    if name is None:
        n = int(conn.execute("SELECT COUNT(*) AS n FROM campaigns;").fetchone()["n"])
        name = f"Campaign {n + 1}"

    cur = conn.execute(
        "INSERT INTO campaigns(name, created_at) VALUES(?, ?);",
        (name, created_at),
    )
    campaign_id = int(cur.lastrowid)

    clubs = conn.execute("SELECT club_id, base_league FROM clubs ORDER BY club_id;").fetchall()
    if not clubs:
        raise ValueError("No clubs found. Import from Excel first.")

    conn.executemany(
        "INSERT INTO campaign_membership(campaign_id, club_id, league) VALUES(?,?,?);",
        [(campaign_id, int(r["club_id"]), str(r["base_league"])) for r in clubs],
    )

    leagues = sorted(set(str(r["base_league"]) for r in clubs))
    for league in leagues:
        _create_season_for_campaign(conn, campaign_id, league, cfg, seed=seed, initial_ratings_source="base")

    conn.commit()
    return campaign_id


def _create_season_for_campaign(
    conn: sqlite3.Connection,
    campaign_id: int,
    league: str,
    cfg: Dict[str, Any],
    *,
    seed: Optional[int],
    initial_ratings_source: str,
    initial_ratings: Optional[Dict[int, Ratings]] = None,
) -> int:
    created_at = utc_now()
    n = int(
        conn.execute(
            "SELECT COUNT(*) AS n FROM seasons WHERE campaign_id=? AND league=?;",
            (campaign_id, league),
        ).fetchone()["n"]
    )
    season_name = f"{league} Season {n + 1} ({campaign_id})"

    cur = conn.execute(
        "INSERT INTO seasons(campaign_id, league, name, created_at, config_json) VALUES(?,?,?,?,?);",
        (campaign_id, league, season_name, created_at, json.dumps(cfg)),
    )
    season_id = int(cur.lastrowid)

    club_rows = conn.execute(
        """
        SELECT c.club_id, c.base_overall, c.base_attack, c.base_defence, c.base_consistency
        FROM campaign_membership cm
        JOIN clubs c ON cm.club_id=c.club_id
        WHERE cm.campaign_id=? AND cm.league=?
        ORDER BY c.club_id;
        """,
        (campaign_id, league),
    ).fetchall()

    if not club_rows:
        raise ValueError(f"No clubs in league='{league}' for campaign_id={campaign_id}")

    now = utc_now()
    rating_rows = []
    for r in club_rows:
        club_id = int(r["club_id"])
        if initial_ratings_source == "base":
            rating_rows.append(
                (
                    season_id,
                    club_id,
                    float(r["base_overall"]),
                    float(r["base_attack"]),
                    float(r["base_defence"]),
                    float(r["base_consistency"]),
                    now,
                )
            )
        else:
            assert initial_ratings is not None
            rr = initial_ratings[club_id]
            rating_rows.append(
                (
                    season_id,
                    club_id,
                    float(rr.overall),
                    float(rr.attack),
                    float(rr.defence),
                    float(rr.consistency),
                    now,
                )
            )

    conn.executemany(
        """
        INSERT INTO season_ratings(season_id, club_id, overall, attack, defence, consistency, updated_at)
        VALUES(?,?,?,?,?,?,?);
        """,
        rating_rows,
    )

    club_ids = [int(r["club_id"]) for r in club_rows]
    rounds = round_robin_schedule(club_ids, double_round=True, seed=seed)
    fixture_rows = []
    for rnd_idx, pairs in enumerate(rounds, start=1):
        for home_id, away_id in pairs:
            fixture_rows.append((season_id, "Regular", int(rnd_idx), int(home_id), int(away_id)))

    conn.executemany(
        "INSERT INTO matches(season_id, stage, round, home_id, away_id) VALUES(?,?,?,?,?);",
        fixture_rows,
    )
    return season_id


# ----------------------------
# Fetch helpers
# ----------------------------
def get_season(conn: sqlite3.Connection, season_id: int) -> sqlite3.Row:
    row = conn.execute(
        "SELECT season_id, campaign_id, league, name, created_at, config_json FROM seasons WHERE season_id=?;",
        (season_id,),
    ).fetchone()
    if row is None:
        raise ValueError(f"Unknown season_id={season_id}")
    return row


def season_clubs(conn: sqlite3.Connection, season_id: int) -> pd.DataFrame:
    return pd.read_sql_query(
        """
        SELECT c.club_id, c.name
        FROM season_ratings sr
        JOIN clubs c ON sr.club_id=c.club_id
        WHERE sr.season_id=?
        ORDER BY c.name;
        """,
        conn,
        params=[season_id],
    )


def ratings_snapshot(conn: sqlite3.Connection, season_id: int) -> pd.DataFrame:
    return pd.read_sql_query(
        """
        SELECT c.name AS club, sr.club_id, sr.overall, sr.attack, sr.defence, sr.consistency, sr.updated_at
        FROM season_ratings sr
        JOIN clubs c ON sr.club_id=c.club_id
        WHERE sr.season_id=?
        ORDER BY c.name;
        """,
        conn,
        params=[season_id],
    )


def matches_df(
    conn: sqlite3.Connection,
    season_id: int,
    *,
    stage: Optional[str] = None,
    played: Optional[bool] = None,
    limit: Optional[int] = None,
) -> pd.DataFrame:
    where = ["m.season_id=?"]
    params: List[Any] = [season_id]
    if stage is not None:
        where.append("m.stage=?")
        params.append(stage)
    if played is True:
        where.append("m.played=1")
    elif played is False:
        where.append("m.played=0")

    sql = f"""
    SELECT
      m.match_id, m.stage, m.round, m.played,
      h.name AS home_team, a.name AS away_team,
      m.home_goals, m.away_goals, m.home_xg, m.away_xg,
      m.extra_time, m.pens_home, m.pens_away, m.played_at
    FROM matches m
    JOIN clubs h ON m.home_id=h.club_id
    JOIN clubs a ON m.away_id=a.club_id
    WHERE {' AND '.join(where)}
    ORDER BY
      CASE m.stage
        WHEN 'Regular' THEN 0
        WHEN 'Playoff-SF' THEN 1
        WHEN 'Playoff-Final' THEN 2
        ELSE 9
      END,
      m.round, m.match_id
    """
    if limit is not None:
        sql += " LIMIT ?"
        params.append(int(limit))

    return pd.read_sql_query(sql, conn, params=params)


def rating_history(conn: sqlite3.Connection, season_id: int, club_id: int) -> pd.DataFrame:
    return pd.read_sql_query(
        """
        SELECT m.stage, m.round, rh.recorded_at, rh.overall, rh.attack, rh.defence
        FROM ratings_history rh
        JOIN matches m ON rh.match_id=m.match_id
        WHERE rh.season_id=? AND rh.club_id=?
        ORDER BY
          CASE m.stage WHEN 'Regular' THEN 0 WHEN 'Playoff-SF' THEN 1 WHEN 'Playoff-Final' THEN 2 ELSE 9 END,
          m.round, rh.history_id;
        """,
        conn,
        params=[season_id, club_id],
    )


# ----------------------------
# Standings
# ----------------------------
def standings(conn: sqlite3.Connection, season_id: int, *, stage: str = "Regular") -> pd.DataFrame:
    m = matches_df(conn, season_id, stage=stage, played=True)
    if m.empty:
        clubs = season_clubs(conn, season_id)
        if clubs.empty:
            return pd.DataFrame()
        table = pd.DataFrame({"Team": clubs["name"]})
        for col in ["P","W","D","L","GF","GA","GD","Pts"]:
            table[col] = 0
        table["Pos"] = range(1, len(table) + 1)
        return table[["Pos","Team","P","W","D","L","GF","GA","GD","Pts"]]

    teams = pd.unique(pd.concat([m["home_team"], m["away_team"]], ignore_index=True))
    table = pd.DataFrame({"Team": teams}).set_index("Team")
    table[["P", "W", "D", "L", "GF", "GA", "Pts"]] = 0

    for _, r in m.iterrows():
        h, a = r["home_team"], r["away_team"]
        hg, ag = int(r["home_goals"]), int(r["away_goals"])
        table.loc[h, "P"] += 1
        table.loc[a, "P"] += 1
        table.loc[h, "GF"] += hg
        table.loc[h, "GA"] += ag
        table.loc[a, "GF"] += ag
        table.loc[a, "GA"] += hg

        if hg > ag:
            table.loc[h, "W"] += 1
            table.loc[a, "L"] += 1
            table.loc[h, "Pts"] += 3
        elif hg < ag:
            table.loc[a, "W"] += 1
            table.loc[h, "L"] += 1
            table.loc[a, "Pts"] += 3
        else:
            table.loc[h, "D"] += 1
            table.loc[a, "D"] += 1
            table.loc[h, "Pts"] += 1
            table.loc[a, "Pts"] += 1

    table["GD"] = table["GF"] - table["GA"]

    # Tie-breaker: Pts, GD, GF, name
    table = table.sort_values(["Pts", "GD", "GF"], ascending=[False, False, False])
    table["Pos"] = range(1, len(table) + 1)
    table = table.reset_index().rename(columns={"index": "Team"})

    # Stable sort by Team name for identical stats
    table = table.sort_values(["Pts","GD","GF","Team"], ascending=[False, False, False, True]).reset_index(drop=True)
    table["Pos"] = range(1, len(table) + 1)
    return table[["Pos", "Team", "P", "W", "D", "L", "GF", "GA", "GD", "Pts"]]


# ----------------------------
# Simulation
# ----------------------------
def _fetch_ratings(conn: sqlite3.Connection, season_id: int, club_id: int) -> Ratings:
    row = conn.execute(
        "SELECT overall, attack, defence, consistency FROM season_ratings WHERE season_id=? AND club_id=?;",
        (season_id, club_id),
    ).fetchone()
    if row is None:
        raise ValueError(f"Missing season_ratings for season_id={season_id}, club_id={club_id}")
    return Ratings(
        overall=float(row["overall"]),
        attack=float(row["attack"]),
        defence=float(row["defence"]),
        consistency=float(row["consistency"]),
    )


def _update_ratings(conn: sqlite3.Connection, season_id: int, club_id: int, r: Ratings) -> None:
    conn.execute(
        """
        UPDATE season_ratings
        SET overall=?, attack=?, defence=?, consistency=?, updated_at=?
        WHERE season_id=? AND club_id=?;
        """,
        (r.overall, r.attack, r.defence, r.consistency, utc_now(), season_id, club_id),
    )


def _stage_order(stage: str) -> int:
    return STAGE_ORDER.get(stage, 99)


def _next_unplayed_block(conn: sqlite3.Connection, season_id: int) -> Optional[Tuple[str, int]]:
    rows = conn.execute(
        """
        SELECT stage, round
        FROM matches
        WHERE season_id=? AND played=0
        ORDER BY
          CASE stage WHEN 'Regular' THEN 0 WHEN 'Playoff-SF' THEN 1 WHEN 'Playoff-Final' THEN 2 ELSE 9 END,
          round
        LIMIT 1;
        """,
        (season_id,),
    ).fetchone()
    if rows is None:
        return None
    return str(rows["stage"]), int(rows["round"])


def season_complete(conn: sqlite3.Connection, season_id: int) -> bool:
    row = conn.execute(
        "SELECT COUNT(*) AS n FROM matches WHERE season_id=? AND played=0;",
        (season_id,),
    ).fetchone()
    return int(row["n"]) == 0


def _ensure_playoffs_if_needed(conn: sqlite3.Connection, season_id: int) -> None:
    season = get_season(conn, season_id)
    league = str(season["league"])
    cfg = json.loads(season["config_json"])

    playoffs_cfg = cfg.get("movement", {}).get("playoffs", {})
    if not playoffs_cfg.get("enabled", True):
        return
    if str(playoffs_cfg.get("league", "Championship")) != league:
        return

    # If regular season isn't finished, don't create playoffs yet.
    row = conn.execute(
        "SELECT COUNT(*) AS n FROM matches WHERE season_id=? AND stage='Regular' AND played=0;",
        (season_id,),
    ).fetchone()
    if int(row["n"]) != 0:
        return

    # Already created?
    exists = conn.execute(
        "SELECT COUNT(*) AS n FROM matches WHERE season_id=? AND stage LIKE 'Playoff-%';",
        (season_id,),
    ).fetchone()
    if int(exists["n"]) > 0:
        return

    places = playoffs_cfg.get("places", [3, 4, 5, 6])
    if not isinstance(places, list) or len(places) != 4:
        places = [3, 4, 5, 6]

    table = standings(conn, season_id, stage="Regular")
    if table.empty or len(table) < max(places):
        return

    # map pos -> team name -> club_id
    pos_to_team = {int(r["Pos"]): str(r["Team"]) for _, r in table.iterrows()}
    names = [pos_to_team[p] for p in places]
    id_map = dict(conn.execute("SELECT name, club_id FROM clubs WHERE name IN (?,?,?,?);", tuple(names)).fetchall())

    seed3 = int(id_map[names[0]])
    seed4 = int(id_map[names[1]])
    seed5 = int(id_map[names[2]])
    seed6 = int(id_map[names[3]])

    max_round = int(
        conn.execute("SELECT COALESCE(MAX(round), 0) AS r FROM matches WHERE season_id=?;", (season_id,)).fetchone()["r"]
    )
    semi_round = max_round + 1

    # semis: 3v6, 4v5 (single leg)
    conn.executemany(
        "INSERT INTO matches(season_id, stage, round, home_id, away_id) VALUES(?,?,?,?,?);",
        [
            (season_id, "Playoff-SF", semi_round, seed3, seed6),
            (season_id, "Playoff-SF", semi_round, seed4, seed5),
        ],
    )
    conn.commit()


def _ensure_final_if_needed(conn: sqlite3.Connection, season_id: int) -> None:
    # Create final once semis are played and final isn't created yet.
    sf_unplayed = conn.execute(
        "SELECT COUNT(*) AS n FROM matches WHERE season_id=? AND stage='Playoff-SF' AND played=0;",
        (season_id,),
    ).fetchone()
    if int(sf_unplayed["n"]) != 0:
        return

    final_exists = conn.execute(
        "SELECT COUNT(*) AS n FROM matches WHERE season_id=? AND stage='Playoff-Final';",
        (season_id,),
    ).fetchone()
    if int(final_exists["n"]) > 0:
        return

    # Determine winners of semis
    semis = conn.execute(
        """
        SELECT match_id, home_id, away_id, home_goals, away_goals, pens_home, pens_away
        FROM matches
        WHERE season_id=? AND stage='Playoff-SF' AND played=1
        ORDER BY match_id;
        """,
        (season_id,),
    ).fetchall()
    if len(semis) != 2:
        return

    winners: List[int] = []
    for m in semis:
        hg = int(m["home_goals"])
        ag = int(m["away_goals"])
        if hg > ag:
            winners.append(int(m["home_id"]))
        elif ag > hg:
            winners.append(int(m["away_id"]))
        else:
            ph = m["pens_home"]
            pa = m["pens_away"]
            if ph is None or pa is None:
                return
            winners.append(int(m["home_id"]) if int(ph) > int(pa) else int(m["away_id"]))

    max_round = int(
        conn.execute("SELECT COALESCE(MAX(round), 0) AS r FROM matches WHERE season_id=?;", (season_id,)).fetchone()["r"]
    )
    final_round = max_round + 1

    # Neutral-ish: pick higher overall as "home" for slight edge (or keep as first winner)
    conn.execute(
        "INSERT INTO matches(season_id, stage, round, home_id, away_id) VALUES(?,?,?,?,?);",
        (season_id, "Playoff-Final", final_round, winners[0], winners[1]),
    )
    conn.commit()


def simulate_next_block(
    conn: sqlite3.Connection,
    season_id: int,
    *,
    seed: Optional[int] = None,
) -> pd.DataFrame:
    """
    Simulates the next unplayed block (same stage+round).
    Returns DataFrame of simulated matches.
    """
    # Ensure playoffs are created as soon as regular season finishes
    _ensure_playoffs_if_needed(conn, season_id)
    _ensure_final_if_needed(conn, season_id)

    nxt = _next_unplayed_block(conn, season_id)
    if nxt is None:
        return pd.DataFrame()

    stage, rnd = nxt
    season = get_season(conn, season_id)
    league = str(season["league"])
    cfg = json.loads(season["config_json"])

    rng = np.random.default_rng(seed)

    rows = conn.execute(
        """
        SELECT match_id, home_id, away_id
        FROM matches
        WHERE season_id=? AND stage=? AND round=? AND played=0
        ORDER BY match_id;
        """,
        (season_id, stage, rnd),
    ).fetchall()

    played_at = utc_now()

    for m in rows:
        match_id = int(m["match_id"])
        home_id = int(m["home_id"])
        away_id = int(m["away_id"])

        home_r = _fetch_ratings(conn, season_id, home_id)
        away_r = _fetch_ratings(conn, season_id, away_id)

        home_xg, away_xg = expected_xg(home_r, away_r, league, cfg)
        hg, ag, hxg_used, axg_used = simulate_90_minutes(
            home_xg, away_xg, home_r.consistency, away_r.consistency, league, cfg, rng
        )

        extra_time = 0
        pens_home = None
        pens_away = None

        # Knockout stages cannot end in draw
        if stage != "Regular" and hg == ag:
            extra_time = 1
            et_hg, et_ag = simulate_extra_time(home_xg, away_xg, home_r.consistency, away_r.consistency, league, cfg, rng)
            hg += et_hg
            ag += et_ag

            if hg == ag:
                pens_home, pens_away = simulate_penalties(home_r.overall, away_r.overall, rng)

        conn.execute(
            """
            UPDATE matches
            SET home_goals=?, away_goals=?, home_xg=?, away_xg=?, played=1, played_at=?,
                extra_time=?, pens_home=?, pens_away=?
            WHERE match_id=?;
            """,
            (hg, ag, float(hxg_used), float(axg_used), played_at, extra_time, pens_home, pens_away, match_id),
        )

        new_home, new_away = update_ratings_after_match(home_r, away_r, hg, ag, home_xg, away_xg, cfg)
        _update_ratings(conn, season_id, home_id, new_home)
        _update_ratings(conn, season_id, away_id, new_away)

        conn.executemany(
            """
            INSERT INTO ratings_history(season_id, match_id, club_id, overall, attack, defence, recorded_at)
            VALUES(?,?,?,?,?,?,?);
            """,
            [
                (season_id, match_id, home_id, new_home.overall, new_home.attack, new_home.defence, played_at),
                (season_id, match_id, away_id, new_away.overall, new_away.attack, new_away.defence, played_at),
            ],
        )

    conn.commit()

    df = matches_df(conn, season_id, stage=stage, played=True)
    df = df[df["round"] == rnd].copy()
    return df


def simulate_season_to_end(conn: sqlite3.Connection, season_id: int, *, seed: Optional[int] = None, max_blocks: Optional[int] = None) -> int:
    blocks = 0
    while True:
        if max_blocks is not None and blocks >= max_blocks:
            break
        df = simulate_next_block(conn, season_id, seed=None if seed is None else seed + blocks)
        if df.empty:
            break
        blocks += 1
    return blocks


# ----------------------------
# Promotion / Relegation
# ----------------------------
def _latest_ratings_for_campaign(conn: sqlite3.Connection, campaign_id: int) -> Dict[Tuple[str, int], Ratings]:
    """
    Returns ratings for each club from their last season in this campaign.
    Keyed by (league, club_id) because a club should be in one league in a campaign.
    """
    seasons = seasons_df(conn, campaign_id)
    out: Dict[Tuple[str, int], Ratings] = {}
    for _, s in seasons.iterrows():
        season_id = int(s["season_id"])
        league = str(s["league"])
        snap = ratings_snapshot(conn, season_id)
        for _, r in snap.iterrows():
            out[(league, int(r["club_id"]))] = Ratings(
                overall=float(r["overall"]),
                attack=float(r["attack"]),
                defence=float(r["defence"]),
                consistency=float(r["consistency"]),
            )
    return out


def _apply_reset_and_tier_delta(base: Ratings, current: Ratings, cfg: Dict[str, Any], delta: float) -> Ratings:
    reg = float(cfg["season_reset"]["regress_to_base"])
    reg = min(1.0, max(0.0, reg))
    overall = (1.0 - reg) * current.overall + reg * base.overall
    attack = (1.0 - reg) * current.attack + reg * base.attack
    defence = (1.0 - reg) * current.defence + reg * base.defence
    # keep consistency mostly stable
    cons = current.consistency

    overall += delta
    attack += delta
    defence += delta

    lo, hi = cfg["evolution"]["bounds"]
    return Ratings(
        overall=clamp(overall, float(lo), float(hi)),
        attack=clamp(attack, float(lo), float(hi)),
        defence=clamp(defence, float(lo), float(hi)),
        consistency=clamp(cons, 1.0, 5.0),
    )


def _base_ratings(conn: sqlite3.Connection, club_id: int) -> Ratings:
    row = conn.execute(
        "SELECT base_overall, base_attack, base_defence, base_consistency FROM clubs WHERE club_id=?;",
        (club_id,),
    ).fetchone()
    return Ratings(
        overall=float(row["base_overall"]),
        attack=float(row["base_attack"]),
        defence=float(row["base_defence"]),
        consistency=float(row["base_consistency"]),
    )


def _playoff_winner(conn: sqlite3.Connection, season_id: int) -> Optional[int]:
    final = conn.execute(
        """
        SELECT home_id, away_id, home_goals, away_goals, pens_home, pens_away, played
        FROM matches
        WHERE season_id=? AND stage='Playoff-Final'
        ORDER BY match_id DESC
        LIMIT 1;
        """,
        (season_id,),
    ).fetchone()
    if final is None or int(final["played"]) == 0:
        return None

    hg = int(final["home_goals"])
    ag = int(final["away_goals"])
    if hg > ag:
        return int(final["home_id"])
    if ag > hg:
        return int(final["away_id"])

    ph = final["pens_home"]
    pa = final["pens_away"]
    if ph is None or pa is None:
        return None
    return int(final["home_id"]) if int(ph) > int(pa) else int(final["away_id"])


def advance_campaign(conn: sqlite3.Connection, campaign_id: int, *, seed: Optional[int] = None) -> int:
    """
    Applies promotion/relegation between Premier and Championship, then creates the next campaign
    with new seasons and carry-over ratings.
    """
    cfg = get_active_config(conn)

    seasons = seasons_df(conn, campaign_id)
    if seasons.empty:
        raise ValueError(f"No seasons found for campaign_id={campaign_id}")

    # Ensure required seasons complete (including playoffs if enabled)
    required_leagues = {"Premier", "Championship"}
    for _, s in seasons.iterrows():
        if str(s["league"]) not in required_leagues:
            continue
        sid = int(s["season_id"])
        if not season_complete(conn, sid):
            raise ValueError("Premier/Championship seasons are incomplete. Simulate them to end before advancing.")

    # Identify key seasons
    premier_row = seasons[seasons["league"] == "Premier"]
    champ_row = seasons[seasons["league"] == "Championship"]
    if premier_row.empty or champ_row.empty:
        raise ValueError("advance_campaign currently expects Premier + Championship seasons in the campaign.")

    premier_season_id = int(premier_row.iloc[0]["season_id"])
    champ_season_id = int(champ_row.iloc[0]["season_id"])

    prem_table = standings(conn, premier_season_id, stage="Regular")
    champ_table = standings(conn, champ_season_id, stage="Regular")
    if prem_table.empty or champ_table.empty:
        raise ValueError("Standings unavailable; something went wrong with season completion.")

    releg_n = int(cfg["movement"]["Premier"]["relegate"])
    auto_n = int(cfg["movement"]["Championship"]["auto_promote"])
    playoff_n = int(cfg["movement"]["Championship"]["playoff_promote"])

    # maps from team name -> club_id
    name_to_id = dict(conn.execute("SELECT name, club_id FROM clubs;").fetchall())

    relegated_names = prem_table.tail(releg_n)["Team"].tolist()
    relegated_ids = [int(name_to_id[n]) for n in relegated_names]

    auto_promoted_names = champ_table.head(auto_n)["Team"].tolist()
    auto_promoted_ids = [int(name_to_id[n]) for n in auto_promoted_names]

    playoff_winner = None
    if playoff_n > 0 and cfg["movement"].get("playoffs", {}).get("enabled", True):
        playoff_winner = _playoff_winner(conn, champ_season_id)
        if playoff_winner is None:
            raise ValueError("Playoff winner not available (final not played).")

    promoted_ids = list(auto_promoted_ids)
    if playoff_winner is not None and playoff_winner not in promoted_ids:
        promoted_ids.append(int(playoff_winner))

    # Next campaign create
    n = int(conn.execute("SELECT COUNT(*) AS n FROM campaigns;").fetchone()["n"])
    new_name = f"Campaign {n + 1}"
    new_campaign_id = int(
        conn.execute("INSERT INTO campaigns(name, created_at) VALUES(?, ?);", (new_name, utc_now())).lastrowid
    )

    # Build membership baseline from current
    current_members = conn.execute(
        "SELECT club_id, league FROM campaign_membership WHERE campaign_id=?;",
        (campaign_id,),
    ).fetchall()
    club_to_league = {int(r["club_id"]): str(r["league"]) for r in current_members}

    # Apply moves
    for cid in relegated_ids:
        club_to_league[cid] = "Championship"
    for cid in promoted_ids:
        club_to_league[cid] = "Premier"

    conn.executemany(
        "INSERT INTO campaign_membership(campaign_id, club_id, league) VALUES(?,?,?);",
        [(new_campaign_id, int(cid), str(lg)) for cid, lg in club_to_league.items()],
    )

    # Ratings carry over (last season ratings), with regression and tier delta
    latest = _latest_ratings_for_campaign(conn, campaign_id)
    promoted_delta = float(cfg["season_reset"]["promoted_delta"])
    relegated_delta = float(cfg["season_reset"]["relegated_delta"])

    # Prepare initial ratings per league season
    leagues = sorted(set(club_to_league.values()))
    for league in leagues:
        # initial ratings for clubs in this league
        club_ids = [cid for cid, lg in club_to_league.items() if lg == league]
        initial: Dict[int, Ratings] = {}
        for cid in club_ids:
            base = _base_ratings(conn, cid)
            # Find previous league (in old campaign) to decide tier delta
            prev_league = None
            for (lg, c), rat in latest.items():
                if c == cid:
                    prev_league = lg
                    current = rat
                    break
            if prev_league is None:
                current = base

            delta = 0.0
            if cid in promoted_ids:
                delta = promoted_delta
            elif cid in relegated_ids:
                delta = relegated_delta

            initial[cid] = _apply_reset_and_tier_delta(base, current, cfg, delta)

        _create_season_for_campaign(
            conn,
            new_campaign_id,
            league,
            cfg,
            seed=seed,
            initial_ratings_source="carry",
            initial_ratings=initial,
        )

    # Log movements
    for cid in promoted_ids:
        conn.execute(
            """
            INSERT INTO movements(from_campaign_id, to_campaign_id, club_id, from_league, to_league, reason, created_at)
            VALUES(?,?,?,?,?,?,?);
            """,
            (campaign_id, new_campaign_id, int(cid), "Championship", "Premier", "Promoted", utc_now()),
        )
    for cid in relegated_ids:
        conn.execute(
            """
            INSERT INTO movements(from_campaign_id, to_campaign_id, club_id, from_league, to_league, reason, created_at)
            VALUES(?,?,?,?,?,?,?);
            """,
            (campaign_id, new_campaign_id, int(cid), "Premier", "Championship", "Relegated", utc_now()),
        )

    conn.commit()
    return new_campaign_id


def movements_df(conn: sqlite3.Connection, *, limit: int = 200) -> pd.DataFrame:
    return pd.read_sql_query(
        """
        SELECT m.movement_id, m.created_at, c.name AS club, m.from_campaign_id, m.to_campaign_id, m.from_league, m.to_league, m.reason
        FROM movements m
        JOIN clubs c ON m.club_id=c.club_id
        ORDER BY m.movement_id DESC
        LIMIT ?;
        """,
        conn,
        params=[int(limit)],
    )
