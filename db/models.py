"""
Database schema definitions and table-creation helpers for Weather Watcher.
"""

from db.connection import get_connection
from config.settings import logger


# ── SQL Statements ───────────────────────────────────────────────────────────

CREATE_RAW_WEATHER = """
CREATE TABLE IF NOT EXISTS raw_weather (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    city        TEXT    NOT NULL,
    raw_json    TEXT    NOT NULL,
    fetched_at  TIMESTAMP DEFAULT (datetime('now'))
);
"""

CREATE_WEATHER_DATA = """
CREATE TABLE IF NOT EXISTS weather_data (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    city            TEXT      NOT NULL,
    country         TEXT,
    latitude        REAL,
    longitude       REAL,
    temperature_c   REAL,
    feels_like_c    REAL,
    temp_min_c      REAL,
    temp_max_c      REAL,
    humidity        INTEGER,
    pressure        INTEGER,
    wind_speed      REAL,
    wind_direction  INTEGER,
    weather_main    TEXT,
    weather_desc    TEXT,
    visibility      INTEGER,
    clouds_pct      INTEGER,
    sunrise         TIMESTAMP,
    sunset          TIMESTAMP,
    fetched_at      TIMESTAMP DEFAULT (datetime('now'))
);
"""

CREATE_QUALITY_LOG = """
CREATE TABLE IF NOT EXISTS quality_log (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    record_id   INTEGER,
    city        TEXT,
    check_name  TEXT    NOT NULL,
    status      TEXT    NOT NULL,   -- PASS / FAIL / WARN
    details     TEXT,
    checked_at  TIMESTAMP DEFAULT (datetime('now'))
);
"""

CREATE_INDEX_CITY = """
CREATE INDEX IF NOT EXISTS idx_weather_data_city
ON weather_data (city);
"""

CREATE_INDEX_FETCHED = """
CREATE INDEX IF NOT EXISTS idx_weather_data_fetched
ON weather_data (fetched_at);
"""


# ── Public Helper ────────────────────────────────────────────────────────────

def init_db(db_path=None):
    """Create all tables and indexes if they don't already exist."""
    with get_connection(db_path) as conn:
        cursor = conn.cursor()
        cursor.execute(CREATE_RAW_WEATHER)
        cursor.execute(CREATE_WEATHER_DATA)
        cursor.execute(CREATE_QUALITY_LOG)
        cursor.execute(CREATE_INDEX_CITY)
        cursor.execute(CREATE_INDEX_FETCHED)
        logger.info("Database initialised — all tables and indexes are ready.")
