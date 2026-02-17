"""
OpenWeatherMap API client with retry logic and structured error handling.
"""

import time
import requests
from config.settings import (
    OPENWEATHER_API_KEY,
    OPENWEATHER_BASE_URL,
    REQUEST_TIMEOUT_SECONDS,
    MAX_RETRIES,
    logger,
)


class WeatherAPIError(Exception):
    """Raised when the weather API returns a non-success response."""


class WeatherClient:
    """Thin wrapper around the OpenWeatherMap *Current Weather* endpoint."""

    def __init__(self, api_key: str = None):
        self.api_key = api_key or OPENWEATHER_API_KEY
        if not self.api_key:
            raise ValueError(
                "OpenWeatherMap API key is not set.  "
                "Create a .env file with OPENWEATHER_API_KEY=your_key"
            )
        self.base_url = OPENWEATHER_BASE_URL
        self.timeout = REQUEST_TIMEOUT_SECONDS

    # ── Public ───────────────────────────────────────────────────────────

    def get_current_weather(self, city: str) -> dict:
        """
        Fetch current weather for *city*.
        Returns the raw JSON dict from OpenWeatherMap.
        Retries up to MAX_RETRIES on transient failures.
        """
        params = {
            "q": city,
            "appid": self.api_key,
            "units": "standard",       # Kelvin — we convert in transform step
        }

        last_error = None
        for attempt in range(1, MAX_RETRIES + 1):
            try:
                logger.debug("API call  [%s]  attempt %d/%d", city, attempt, MAX_RETRIES)
                response = requests.get(
                    self.base_url,
                    params=params,
                    timeout=self.timeout,
                )
                response.raise_for_status()
                data = response.json()
                logger.info("Fetched weather for %s  (HTTP %d)", city, response.status_code)
                return data

            except requests.exceptions.HTTPError as exc:
                status = exc.response.status_code if exc.response else None
                # Don't retry on client errors (except 429 rate-limit)
                if status and 400 <= status < 500 and status != 429:
                    logger.error("Client error %s for city '%s': %s", status, city, exc)
                    raise WeatherAPIError(
                        f"API returned {status} for '{city}': {exc}"
                    ) from exc
                last_error = exc

            except (requests.exceptions.ConnectionError,
                    requests.exceptions.Timeout) as exc:
                last_error = exc

            # Exponential back-off: 1 s, 2 s, 4 s …
            wait = 2 ** (attempt - 1)
            logger.warning(
                "Attempt %d/%d failed for '%s' — retrying in %ds  (%s)",
                attempt, MAX_RETRIES, city, wait, last_error,
            )
            time.sleep(wait)

        raise WeatherAPIError(
            f"All {MAX_RETRIES} attempts failed for '{city}': {last_error}"
        )
