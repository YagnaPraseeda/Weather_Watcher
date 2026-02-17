"""
Load step — batch-insert transformed records into the ``weather_data`` table.
"""

from db.connection import get_connection
from config.settings import logger

# Column order must match the INSERT statement below
_COLUMNS = [
    "city", "country", "latitude", "longitude",
    "temperature_c", "feels_like_c", "temp_min_c", "temp_max_c",
    "humidity", "pressure",
    "wind_speed", "wind_direction",
    "weather_main", "weather_desc",
    "visibility", "clouds_pct",
    "sunrise", "sunset", "fetched_at",
]

_INSERT_SQL = f"""
INSERT INTO weather_data ({', '.join(_COLUMNS)})
VALUES ({', '.join('?' for _ in _COLUMNS)})
"""


def load(records: list[dict]) -> int:
    """
    Insert *records* into ``weather_data`` inside a single transaction.

    Parameters
    ----------
    records : list[dict]
        Output of :func:`etl.transform.transform`.

    Returns
    -------
    int
        Number of rows successfully inserted.
    """
    if not records:
        logger.warning("Load called with an empty record list — nothing to insert.")
        return 0

    rows = [tuple(rec.get(col) for col in _COLUMNS) for rec in records]

    with get_connection() as conn:
        conn.executemany(_INSERT_SQL, rows)
        count = len(rows)

    logger.info("Loaded %d rows into weather_data", count)
    return count
