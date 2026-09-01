import sqlite3
import os
import json
from league_app.db import connect, init_db
from league_app.config import coerce_config, DEFAULT_CONFIG
from league_app.engine import get_active_config, set_active_config, clubs_df

DB_PATH = "/data/leoland_league.db"
os.makedirs("/data", exist_ok=True)

conn = connect(DB_PATH)
init_db(conn)

# Seed Leoland clubs if not present
clubs = [
    ("Northhaven Mariners", "Premier", 78, 76, 75, 3.5),
    ("Leograd Assembly", "Premier", 82, 80, 78, 4.0),
    ("Greenfold Forest", "Premier", 74, 72, 80, 4.2),
    ("Southwatch Forge", "Premier", 76, 78, 70, 3.0),
    ("Frostmere Lights", "Premier", 71, 68, 75, 3.8),
]

cur = conn.cursor()
for name, league, overall, attack, defence, consistency in clubs:
    cur.execute("""
        INSERT OR IGNORE INTO clubs (name, base_league, base_overall, base_attack, base_defence, base_consistency)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (name, league, overall, attack, defence, consistency))

conn.commit()

# Set config
cfg = coerce_config(DEFAULT_CONFIG)
set_active_config(conn, cfg)

# Create a campaign if none
campaigns = list(conn.execute("SELECT * FROM campaigns").fetchall())
if not campaigns:
    cur.execute("INSERT INTO campaigns (name, created_at) VALUES (?, datetime('now'))", ("Leoland 2026-27",))
    campaign_id = cur.lastrowid
    # Add all to Premier
    for name, _, _, _, _, _ in clubs:
        club_row = conn.execute("SELECT club_id FROM clubs WHERE name=?", (name,)).fetchone()
        if club_row:
            cur.execute("""
                INSERT OR IGNORE INTO campaign_membership (campaign_id, club_id, league)
                VALUES (?, ?, 'Premier')
            """, (campaign_id, club_row[0]))
    conn.commit()
    print(f"Created campaign {campaign_id}")
else:
    print("Campaigns exist")

print("Leoland footy DB initialized with", len(clubs), "clubs")
print("DB at", DB_PATH)
