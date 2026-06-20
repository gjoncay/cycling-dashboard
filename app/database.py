"""SQLite access layer. Stdlib sqlite3, no ORM — the schema is small and fixed."""
import os
import sqlite3
from contextlib import contextmanager

from .config import DB_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS activities (
    activity_id           BIGINT PRIMARY KEY,
    name                  VARCHAR(255) NOT NULL,
    distance              FLOAT NOT NULL,
    moving_time           INTEGER NOT NULL,
    elapsed_time          INTEGER NOT NULL,
    total_elevation_gain  FLOAT NOT NULL,
    sport_type            VARCHAR(50) NOT NULL,
    start_date            TIMESTAMP NOT NULL,
    summary_polyline      TEXT,
    gear_id               VARCHAR(50),
    average_watts         FLOAT,
    max_watts             FLOAT,
    weighted_average_watts FLOAT,
    kilojoules            FLOAT,
    device_watts          INTEGER
);

CREATE TABLE IF NOT EXISTS journal_notes (
    note_id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    activity_id             BIGINT UNIQUE NOT NULL,
    ride_conditions_weather TEXT,
    notes_markdown          TEXT,
    tire_pressure_front     FLOAT,
    tire_pressure_rear      FLOAT,
    suspension_settings     TEXT,
    updated_at              TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (activity_id) REFERENCES activities(activity_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS strava_auth (
    id            INTEGER PRIMARY KEY,
    access_token  TEXT NOT NULL,
    refresh_token TEXT NOT NULL,
    expires_at    INTEGER NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_activities_start ON activities(start_date);
CREATE INDEX IF NOT EXISTS idx_activities_sport ON activities(sport_type);
"""


# Columns added after the original schema shipped — backfilled on existing DBs.
_LATER_COLUMNS = {
    "average_watts": "FLOAT",
    "max_watts": "FLOAT",
    "weighted_average_watts": "FLOAT",
    "kilojoules": "FLOAT",
    "device_watts": "INTEGER",
}


def init_db() -> None:
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    with get_db() as db:
        db.executescript(SCHEMA)
        # Add any columns missing on a pre-existing activities table.
        existing = {r["name"] for r in db.execute("PRAGMA table_info(activities)")}
        for name, col_type in _LATER_COLUMNS.items():
            if name not in existing:
                db.execute(f"ALTER TABLE activities ADD COLUMN {name} {col_type}")


@contextmanager
def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
