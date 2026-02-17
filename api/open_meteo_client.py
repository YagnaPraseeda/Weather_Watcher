"""
Open-Meteo API client — free, no API key required.
Uses the Open-Meteo geocoding + forecast endpoints.
"""

import requests
from config.settings import REQUEST_TIMEOUT_SECONDS, MAX_RETRIES, logger
import time


GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"

# Current weather variables to request
_CURRENT_PARAMS = (
    "temperature_2m,relative_humidity_2m,apparent_temperature,"
    "pressure_msl,cloud_cover,wind_speed_10m,wind_direction_10m,"
    "weather_code"
)


class OpenMeteoError(Exception):
    """Raised when the Open-Meteo API returns an error."""


class OpenMeteoClient:
    """Client for the Open-Meteo weather API (no key required)."""

    def __init__(self):
        self.timeout = REQUEST_TIMEOUT_SECONDS
        self._geo_cache: dict[str, dict] = {}      # city -> {lat, lon, country, name}

    # ── Geocoding ────────────────────────────────────────────────────────

    def _geocode(self, city: str) -> dict:
        """Resolve *city* to lat/lon using Open-Meteo geocoding API."""
        if city in self._geo_cache:
            return self._geo_cache[city]

        resp = requests.get(
            GEOCODING_URL,
            params={"name": city, "count": 1, "language": "en", "format": "json"},
            timeout=self.timeout,
        )
        resp.raise_for_status()
        data = resp.json()

        results = data.get("results")
        if not results:
            raise OpenMeteoError(f"City '{city}' not found by geocoding API")

        loc = results[0]
        geo = {
            "latitude": loc["latitude"],
            "longitude": loc["longitude"],
            "country": loc.get("country_code", ""),
            "name": loc.get("name", city),
        }
        self._geo_cache[city] = geo
        return geo

    # ── Current Weather ──────────────────────────────────────────────────

    def get_current_weather(self, city: str) -> dict:
        """
        Fetch current weather for *city*.
        Returns a dict with the raw Open-Meteo response plus geocoding info.
        """
        last_error = None
        for attempt in range(1, MAX_RETRIES + 1):
            try:
                geo = self._geocode(city)

                resp = requests.get(
                    FORECAST_URL,
                    params={
                        "latitude": geo["latitude"],
                        "longitude": geo["longitude"],
                        "current": _CURRENT_PARAMS,
                        "timezone": "UTC",
                    },
                    timeout=self.timeout,
                )
                resp.raise_for_status()
                data = resp.json()

                # Attach geocoding metadata so transform can use it
                data["_geo"] = geo
                data["_requested_city"] = city

                logger.info("Fetched weather for %s via Open-Meteo", city)
                return data

            except (requests.exceptions.RequestException, OpenMeteoError) as exc:
                last_error = exc
                if attempt < MAX_RETRIES:
                    wait = 2 ** (attempt - 1)
                    logger.warning(
                        "Attempt %d/%d failed for '%s' — retrying in %ds  (%s)",
                        attempt, MAX_RETRIES, city, wait, exc,
                    )
                    time.sleep(wait)

        raise OpenMeteoError(
            f"All {MAX_RETRIES} attempts failed for '{city}': {last_error}"
        )
