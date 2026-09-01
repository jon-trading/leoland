from __future__ import annotations

from typing import Any, Dict, Optional, Tuple
import json
import sqlite3

import numpy as np
import pandas as pd

from .sim import Ratings, expected_xg, simulate_90_minutes, update_ratings_after_match


def _load_season_cfg(conn: sqlite3.Connection, season_id: int) -> Tuple[str, Dict[str, Any]]:
    row = conn.execute("SELECT league, config_json FROM seasons WHERE season_id=?;", (season_id,)).fetchone()
    if row is None:
        raise ValueError(f"Unknown season_id={season_id}")
    return str(row["league"]), json.loads(row["config_json"])


def _club_name_map(conn: sqlite3.Connection, season_id: int) -> Dict[int, str]:
    rows = conn.execute(
        """
        SELECT c.club_id, c.name
        FROM season_ratings sr JOIN clubs c ON sr.club_id=c.club_id
        WHERE sr.season_id=?;
        """,
        (season_id,),
    ).fetchall()
    return {int(r["club_id"]): str(r["name"]) for r in rows}


def _current_ratings(conn: sqlite3.Connection, season_id: int) -> Dict[int, Ratings]:
    rows = conn.execute(
        "SELECT club_id, overall, attack, defence, consistency FROM season_ratings WHERE season_id=?;",
        (season_id,),
    ).fetchall()
    return {
        int(r["club_id"]): Ratings(
            overall=float(r["overall"]),
            attack=float(r["attack"]),
            defence=float(r["defence"]),
            consistency=float(r["consistency"]),
        )
        for r in rows
    }


def _current_table_state(conn: sqlite3.Connection, season_id: int) -> pd.DataFrame:
    df = pd.read_sql_query(
        """
        SELECT
          m.home_id, m.away_id, m.home_goals, m.away_goals
        FROM matches m
        WHERE m.season_id=? AND m.stage='Regular' AND m.played=1;
        """,
        conn,
        params=[season_id],
    )
    # Build state
    club_map = _club_name_map(conn, season_id)
    ids = sorted(club_map.keys())
    table = pd.DataFrame({"club_id": ids})
    table["team"] = table["club_id"].map(club_map)
    table[["P","W","D","L","GF","GA","Pts"]] = 0

    for _, r in df.iterrows():
        h = int(r["home_id"])
        a = int(r["away_id"])
        hg = int(r["home_goals"])
        ag = int(r["away_goals"])

        table.loc[table["club_id"] == h, "P"] += 1
        table.loc[table["club_id"] == a, "P"] += 1
        table.loc[table["club_id"] == h, "GF"] += hg
        table.loc[table["club_id"] == h, "GA"] += ag
        table.loc[table["club_id"] == a, "GF"] += ag
        table.loc[table["club_id"] == a, "GA"] += hg

        if hg > ag:
            table.loc[table["club_id"] == h, "W"] += 1
            table.loc[table["club_id"] == a, "L"] += 1
            table.loc[table["club_id"] == h, "Pts"] += 3
        elif hg < ag:
            table.loc[table["club_id"] == a, "W"] += 1
            table.loc[table["club_id"] == h, "L"] += 1
            table.loc[table["club_id"] == a, "Pts"] += 3
        else:
            table.loc[table["club_id"].isin([h, a]), "D"] += 1
            table.loc[table["club_id"].isin([h, a]), "Pts"] += 1

    table["GD"] = table["GF"] - table["GA"]
    return table


def forecast_regular_season(
    conn: sqlite3.Connection,
    season_id: int,
    *,
    sims: int = 1000,
    seed: Optional[int] = None,
    evolve: bool = False,
) -> pd.DataFrame:
    """
    Monte Carlo forecast for the remaining REGULAR season.
    Returns a DataFrame with probabilities & expectations.
    """
    league, cfg = _load_season_cfg(conn, season_id)
    rng = np.random.default_rng(seed)

    remaining = pd.read_sql_query(
        """
        SELECT match_id, home_id, away_id
        FROM matches
        WHERE season_id=? AND stage='Regular' AND played=0
        ORDER BY round, match_id;
        """,
        conn,
        params=[season_id],
    )
    club_map = _club_name_map(conn, season_id)
    n_teams = len(club_map)

    base_state = _current_table_state(conn, season_id)
    base_state = base_state.set_index("club_id")

    base_ratings = _current_ratings(conn, season_id)

    pos_counts = {cid: np.zeros(n_teams, dtype=np.int32) for cid in club_map.keys()}
    pts_sum = {cid: 0.0 for cid in club_map.keys()}

    for s in range(int(sims)):
        table = base_state.copy()
        ratings = {cid: Ratings(**r.__dict__) for cid, r in base_ratings.items()}

        for _, m in remaining.iterrows():
            hid = int(m["home_id"])
            aid = int(m["away_id"])
            hr = ratings[hid]
            ar = ratings[aid]

            hxg, axg = expected_xg(hr, ar, league, cfg)
            hg, ag, _, _ = simulate_90_minutes(hxg, axg, hr.consistency, ar.consistency, league, cfg, rng)

            # update table
            table.loc[hid, "P"] += 1
            table.loc[aid, "P"] += 1
            table.loc[hid, "GF"] += hg
            table.loc[hid, "GA"] += ag
            table.loc[aid, "GF"] += ag
            table.loc[aid, "GA"] += hg

            if hg > ag:
                table.loc[hid, "W"] += 1
                table.loc[aid, "L"] += 1
                table.loc[hid, "Pts"] += 3
            elif hg < ag:
                table.loc[aid, "W"] += 1
                table.loc[hid, "L"] += 1
                table.loc[aid, "Pts"] += 3
            else:
                table.loc[hid, "D"] += 1
                table.loc[aid, "D"] += 1
                table.loc[hid, "Pts"] += 1
                table.loc[aid, "Pts"] += 1

            if evolve:
                new_h, new_a = update_ratings_after_match(hr, ar, hg, ag, hxg, axg, cfg)
                ratings[hid] = new_h
                ratings[aid] = new_a

        table["GD"] = table["GF"] - table["GA"]

        # rank
        df = table.reset_index()
        df["team"] = df["club_id"].map(club_map)
        df = df.sort_values(["Pts", "GD", "GF", "team"], ascending=[False, False, False, True]).reset_index(drop=True)
        df["pos"] = np.arange(1, len(df) + 1)

        for _, r in df.iterrows():
            cid = int(r["club_id"])
            pos = int(r["pos"]) - 1
            pos_counts[cid][pos] += 1
            pts_sum[cid] += float(r["Pts"])

    out_rows = []
    for cid, name in club_map.items():
        probs = pos_counts[cid] / max(1, sims)
        exp_pos = float(np.sum((np.arange(1, n_teams + 1) * probs)))
        exp_pts = float(pts_sum[cid] / max(1, sims))
        out_rows.append(
            {
                "Team": name,
                "ExpPts": round(exp_pts, 2),
                "AvgPos": round(exp_pos, 2),
                "Title%": round(100.0 * probs[0], 2),
                "Top4%": round(100.0 * probs[:4].sum(), 2) if n_teams >= 4 else round(100.0 * probs[0], 2),
                "Releg%": round(100.0 * probs[-3:].sum(), 2) if n_teams >= 20 else round(100.0 * probs[-3:].sum(), 2),
            }
        )

    out = pd.DataFrame(out_rows)
    out = out.sort_values(["Title%", "Top4%", "ExpPts"], ascending=[False, False, False]).reset_index(drop=True)
    return out
