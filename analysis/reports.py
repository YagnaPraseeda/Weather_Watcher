"""
Analysis and reporting module for Weather Watcher.
Provides query-based reports printed as formatted tables using ``tabulate``.
"""

from tabulate import tabulate
from db.connection import get_connection
from config.settings import logger


# ── Helpers ──────────────────────────────────────────────────────────────────

def _rows_to_dicts(cursor) -> list[dict]:
    """Convert sqlite3.Row results to a list of plain dicts."""
    return [dict(row) for row in cursor.fetchall()]


def _print_table(rows: list[dict], title: str = ""):
    """Pretty-print a list of dicts as a table."""
    if not rows:
        print(f"\n  {title}\n  (no data)\n")
        return
    if title:
        print(f"\n  -- {title} {'-' * max(1, 60 - len(title))}\n")
    print(tabulate(rows, headers="keys", tablefmt="rounded_outline", floatfmt=".1f"))
    print()


# ── Public Reports ───────────────────────────────────────────────────────────

def get_latest_weather(city: str = None):
    """
    Show the most recent weather reading for each city (or a specific city).
    """
    sql = """
        SELECT city, country, temperature_c, feels_like_c,
               humidity, pressure, wind_speed, weather_main,
               weather_desc, clouds_pct, fetched_at
        FROM weather_data
        WHERE id IN (
            SELECT MAX(id) FROM weather_data
            {where}
            GROUP BY city
        )
        ORDER BY city
    """
    params = ()
    where = ""
    if city:
        where = "WHERE city = ?"
        params = (city,)
    sql = sql.format(where=where)

    with get_connection() as conn:
        rows = _rows_to_dicts(conn.execute(sql, params))

    _print_table(rows, f"Latest Weather{f' — {city}' if city else ''}")
    return rows


def get_city_summary(city: str, days: int = 7):
    """
    Show avg / min / max temperature, humidity, and wind speed
    over the last *days* days for *city*.
    """
    sql = """
        SELECT
            city,
            COUNT(*)                        AS readings,
            ROUND(AVG(temperature_c), 1)    AS avg_temp_c,
            ROUND(MIN(temperature_c), 1)    AS min_temp_c,
            ROUND(MAX(temperature_c), 1)    AS max_temp_c,
            ROUND(AVG(humidity), 0)         AS avg_humidity,
            ROUND(AVG(wind_speed), 1)       AS avg_wind_speed,
            MIN(fetched_at)                 AS from_dt,
            MAX(fetched_at)                 AS to_dt
        FROM weather_data
        WHERE city = ?
          AND fetched_at >= datetime('now', ?)
    """
    params = (city, f"-{days} days")

    with get_connection() as conn:
        rows = _rows_to_dicts(conn.execute(sql, params))

    _print_table(rows, f"{city} — {days}-Day Summary")
    return rows


def get_all_cities_comparison():
    """
    Side-by-side comparison of the latest reading for every tracked city.
    """
    sql = """
        SELECT city, temperature_c, humidity, pressure,
               wind_speed, weather_main, fetched_at
        FROM weather_data
        WHERE id IN (
            SELECT MAX(id) FROM weather_data GROUP BY city
        )
        ORDER BY temperature_c DESC
    """
    with get_connection() as conn:
        rows = _rows_to_dicts(conn.execute(sql))

    _print_table(rows, "All Cities — Comparison (sorted by temperature)")
    return rows


def get_temperature_trend(city: str, days: int = 7):
    """
    Show individual temperature readings over the last *days* days.
    """
    sql = """
        SELECT fetched_at, temperature_c, feels_like_c,
               humidity, weather_desc
        FROM weather_data
        WHERE city = ?
          AND fetched_at >= datetime('now', ?)
        ORDER BY fetched_at
    """
    params = (city, f"-{days} days")

    with get_connection() as conn:
        rows = _rows_to_dicts(conn.execute(sql, params))

    _print_table(rows, f"{city} — Temperature Trend ({days} days)")
    return rows


def get_quality_summary():
    """Show a summary of recent data-quality check results."""
    sql = """
        SELECT status, COUNT(*) AS count
        FROM quality_log
        GROUP BY status
        ORDER BY status
    """
    with get_connection() as conn:
        rows = _rows_to_dicts(conn.execute(sql))

    _print_table(rows, "Data Quality Summary")
    return rows
