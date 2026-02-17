"""
Extract step — pull raw weather data from the configured API provider
and persist the raw JSON into the raw_weather table.
"""

import json
from datetime import datetime, timezone

from api.weather_client import WeatherClient, WeatherAPIError
from api.open_meteo_client import OpenMeteoClient, OpenMeteoError
from db.connection import get_connection
from config.settings import DEFAULT_CITIES, WEATHER_PROVIDER, logger


def _get_client(provider: str = None):
    """Return the appropriate weather client for the given provider."""
    provider = provider or WEATHER_PROVIDER
    if provider == "openweathermap":
        return WeatherClient(), "openweathermap"
    else:
        return OpenMeteoClient(), "open_meteo"


def extract(cities: list[str] = None, provider: str = None) -> list[dict]:
    """
    Fetch current weather for each city in *cities* (defaults to
    ``DEFAULT_CITIES``).  Each successful response is stored verbatim
    in the ``raw_weather`` table.

    Parameters
    ----------
    cities : list[str], optional
        List of city names to fetch.
    provider : str, optional
        "open_meteo" or "openweathermap". Defaults to config setting.

    Returns
    -------
    list[dict]
        A list of dicts, each containing:
        - ``city``      : the requested city name
        - ``raw_json``  : the full API response as a Python dict
        - ``fetched_at``: UTC ISO-8601 timestamp
        - ``provider``  : which API was used
    """
    cities = cities or DEFAULT_CITIES
    client, prov_name = _get_client(provider)
    results = []

    logger.info("Using weather provider: %s", prov_name)

    for city in cities:
        try:
            raw = client.get_current_weather(city)
            fetched_at = datetime.now(timezone.utc).isoformat()

            # Persist raw JSON
            with get_connection() as conn:
                conn.execute(
                    "INSERT INTO raw_weather (city, raw_json, fetched_at) VALUES (?, ?, ?)",
                    (city, json.dumps(raw), fetched_at),
                )

            results.append({
                "city": city,
                "raw_json": raw,
                "fetched_at": fetched_at,
                "provider": prov_name,
            })
            logger.info("Extracted raw data for %s", city)

        except (WeatherAPIError, OpenMeteoError) as exc:
            logger.error("Extraction failed for %s: %s", city, exc)

    logger.info("Extraction complete -- %d/%d cities succeeded", len(results), len(cities))
    return results
