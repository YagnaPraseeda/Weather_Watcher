"""
Transform step — parse raw weather JSON (from either OpenWeatherMap or
Open-Meteo) into a clean, flat record matching the ``weather_data`` schema.
"""

from datetime import datetime, timezone
from config.settings import logger


# ── WMO Weather Codes → descriptions ────────────────────────────────────────
_WMO_CODES = {
    0: ("Clear", "clear sky"),
    1: ("Clear", "mainly clear"),
    2: ("Clouds", "partly cloudy"),
    3: ("Clouds", "overcast"),
    45: ("Fog", "fog"),
    48: ("Fog", "depositing rime fog"),
    51: ("Drizzle", "light drizzle"),
    53: ("Drizzle", "moderate drizzle"),
    55: ("Drizzle", "dense drizzle"),
    61: ("Rain", "slight rain"),
    63: ("Rain", "moderate rain"),
    65: ("Rain", "heavy rain"),
    71: ("Snow", "slight snowfall"),
    73: ("Snow", "moderate snowfall"),
    75: ("Snow", "heavy snowfall"),
    80: ("Rain", "slight rain showers"),
    81: ("Rain", "moderate rain showers"),
    82: ("Rain", "violent rain showers"),
    95: ("Thunderstorm", "thunderstorm"),
    96: ("Thunderstorm", "thunderstorm with slight hail"),
    99: ("Thunderstorm", "thunderstorm with heavy hail"),
}


def _kelvin_to_celsius(k: float | None) -> float | None:
    """Convert Kelvin to Celsius, returning None for missing values."""
    if k is None:
        return None
    return round(k - 273.15, 2)


def _unix_to_iso(ts: int | None, tz_offset: int = 0) -> str | None:
    """Convert a Unix timestamp to an ISO-8601 UTC string."""
    if ts is None:
        return None
    return datetime.fromtimestamp(ts, tz=timezone.utc).isoformat()


# ── OpenWeatherMap transform ─────────────────────────────────────────────────

def _transform_openweathermap(raw: dict, fetched_at: str = None) -> dict:
    """Transform an OpenWeatherMap response into a flat record."""
    main = raw.get("main", {})
    wind = raw.get("wind", {})
    sys  = raw.get("sys", {})
    coord = raw.get("coord", {})
    weather_list = raw.get("weather", [{}])
    weather = weather_list[0] if weather_list else {}

    return {
        "city":           raw.get("name", ""),
        "country":        sys.get("country"),
        "latitude":       coord.get("lat"),
        "longitude":      coord.get("lon"),
        "temperature_c":  _kelvin_to_celsius(main.get("temp")),
        "feels_like_c":   _kelvin_to_celsius(main.get("feels_like")),
        "temp_min_c":     _kelvin_to_celsius(main.get("temp_min")),
        "temp_max_c":     _kelvin_to_celsius(main.get("temp_max")),
        "humidity":       main.get("humidity"),
        "pressure":       main.get("pressure"),
        "wind_speed":     wind.get("speed"),
        "wind_direction": wind.get("deg"),
        "weather_main":   weather.get("main"),
        "weather_desc":   weather.get("description"),
        "visibility":     raw.get("visibility"),
        "clouds_pct":     raw.get("clouds", {}).get("all"),
        "sunrise":        _unix_to_iso(sys.get("sunrise")),
        "sunset":         _unix_to_iso(sys.get("sunset")),
        "fetched_at":     fetched_at or datetime.now(timezone.utc).isoformat(),
    }


# ── Open-Meteo transform ────────────────────────────────────────────────────

def _transform_open_meteo(raw: dict, fetched_at: str = None) -> dict:
    """Transform an Open-Meteo response into a flat record."""
    current = raw.get("current", {})
    geo = raw.get("_geo", {})
    wmo_code = current.get("weather_code")
    weather_main, weather_desc = _WMO_CODES.get(wmo_code, ("Unknown", f"WMO code {wmo_code}"))

    return {
        "city":           geo.get("name", raw.get("_requested_city", "")),
        "country":        geo.get("country"),
        "latitude":       raw.get("latitude"),
        "longitude":      raw.get("longitude"),
        "temperature_c":  current.get("temperature_2m"),
        "feels_like_c":   current.get("apparent_temperature"),
        "temp_min_c":     None,          # Open-Meteo current doesn't provide min/max
        "temp_max_c":     None,
        "humidity":       current.get("relative_humidity_2m"),
        "pressure":       current.get("pressure_msl"),
        "wind_speed":     current.get("wind_speed_10m"),
        "wind_direction": current.get("wind_direction_10m"),
        "weather_main":   weather_main,
        "weather_desc":   weather_desc,
        "visibility":     None,          # not available in Open-Meteo current
        "clouds_pct":     current.get("cloud_cover"),
        "sunrise":        None,
        "sunset":         None,
        "fetched_at":     fetched_at or datetime.now(timezone.utc).isoformat(),
    }


# ── Public API ───────────────────────────────────────────────────────────────

def transform_record(raw: dict, fetched_at: str = None, provider: str = "open_meteo") -> dict:
    """
    Transform a single raw API response dict into a flat dict matching
    the ``weather_data`` table columns.
    """
    if provider == "openweathermap":
        return _transform_openweathermap(raw, fetched_at)
    else:
        return _transform_open_meteo(raw, fetched_at)


def transform(raw_records: list[dict]) -> list[dict]:
    """
    Transform a batch of raw records.

    Parameters
    ----------
    raw_records : list[dict]
        Output of :func:`etl.extract.extract`.

    Returns
    -------
    list[dict]
        Cleaned, flat records ready for loading.
    """
    transformed = []
    for rec in raw_records:
        try:
            provider = rec.get("provider", "open_meteo")
            clean = transform_record(rec["raw_json"], rec.get("fetched_at"), provider)
            transformed.append(clean)
        except Exception as exc:
            logger.error("Transform failed for %s: %s", rec.get("city", "?"), exc)

    logger.info("Transformed %d/%d records", len(transformed), len(raw_records))
    return transformed
