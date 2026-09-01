from __future__ import annotations

import sqlite3
from typing import Optional, Sequence, Tuple


SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS clubs (
  club_id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL UNIQUE,
  base_league TEXT NOT NULL,
  base_overall REAL NOT NULL,
  base_attack REAL NOT NULL,
  base_defence REAL NOT NULL,
  base_consistency REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS campaigns (
  campaign_id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS campaign_membership (
  campaign_id INTEGER NOT NULL,
  club_id INTEGER NOT NULL,
  league TEXT NOT NULL,
  PRIMARY KEY (campaign_id, club_id),
  FOREIGN KEY (campaign_id) REFERENCES campaigns(campaign_id) ON DELETE CASCADE,
  FOREIGN KEY (club_id) REFERENCES clubs(club_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS seasons (
  season_id INTEGER PRIMARY KEY AUTOINCREMENT,
  campaign_id INTEGER NOT NULL,
  league TEXT NOT NULL,
  name TEXT NOT NULL,
  created_at TEXT NOT NULL,
  config_json TEXT NOT NULL,
  FOREIGN KEY (campaign_id) REFERENCES campaigns(campaign_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS season_ratings (
  season_id INTEGER NOT NULL,
  club_id INTEGER NOT NULL,
  overall REAL NOT NULL,
  attack REAL NOT NULL,
  defence REAL NOT NULL,
  consistency REAL NOT NULL,
  updated_at TEXT NOT NULL,
  PRIMARY KEY (season_id, club_id),
  FOREIGN KEY (season_id) REFERENCES seasons(season_id) ON DELETE CASCADE,
  FOREIGN KEY (club_id) REFERENCES clubs(club_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS matches (
  match_id INTEGER PRIMARY KEY AUTOINCREMENT,
  season_id INTEGER NOT NULL,
  stage TEXT NOT NULL DEFAULT 'Regular',
  round INTEGER NOT NULL,
  home_id INTEGER NOT NULL,
  away_id INTEGER NOT NULL,
  home_goals INTEGER,
  away_goals INTEGER,
  home_xg REAL,
  away_xg REAL,
  played INTEGER NOT NULL DEFAULT 0,
  played_at TEXT,
  extra_time INTEGER NOT NULL DEFAULT 0,
  pens_home INTEGER,
  pens_away INTEGER,
  FOREIGN KEY (season_id) REFERENCES seasons(season_id) ON DELETE CASCADE,
  FOREIGN KEY (home_id) REFERENCES clubs(club_id),
  FOREIGN KEY (away_id) REFERENCES clubs(club_id)
);

CREATE INDEX IF NOT EXISTS idx_matches_season_played
  ON matches(season_id, played, stage, round);

CREATE TABLE IF NOT EXISTS ratings_history (
  history_id INTEGER PRIMARY KEY AUTOINCREMENT,
  season_id INTEGER NOT NULL,
  match_id INTEGER NOT NULL,
  club_id INTEGER NOT NULL,
  overall REAL NOT NULL,
  attack REAL NOT NULL,
  defence REAL NOT NULL,
  recorded_at TEXT NOT NULL,
  FOREIGN KEY(season_id) REFERENCES seasons(season_id) ON DELETE CASCADE,
  FOREIGN KEY(match_id) REFERENCES matches(match_id) ON DELETE CASCADE,
  FOREIGN KEY(club_id) REFERENCES clubs(club_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS movements (
  movement_id INTEGER PRIMARY KEY AUTOINCREMENT,
  from_campaign_id INTEGER NOT NULL,
  to_campaign_id INTEGER NOT NULL,
  club_id INTEGER NOT NULL,
  from_league TEXT NOT NULL,
  to_league TEXT NOT NULL,
  reason TEXT NOT NULL,
  created_at TEXT NOT NULL,
  FOREIGN KEY(from_campaign_id) REFERENCES campaigns(campaign_id) ON DELETE CASCADE,
  FOREIGN KEY(to_campaign_id) REFERENCES campaigns(campaign_id) ON DELETE CASCADE,
  FOREIGN KEY(club_id) REFERENCES clubs(club_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS settings (
  key TEXT PRIMARY KEY,
  value TEXT NOT NULL
);
"""


def connect(db_path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db(conn: sqlite3.Connection) -> None:
    conn.executescript(SCHEMA_SQL)
    conn.commit()


def table_columns(conn: sqlite3.Connection, table: str) -> Sequence[str]:
    cur = conn.execute(f"PRAGMA table_info({table});")
    return [r["name"] for r in cur.fetchall()]


def ensure_setting(conn: sqlite3.Connection, key: str, default_value: str) -> None:
    conn.execute(
        "INSERT OR IGNORE INTO settings(key, value) VALUES(?, ?);",
        (key, default_value),
    )
    conn.commit()
