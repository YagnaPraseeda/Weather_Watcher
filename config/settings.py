"""
Weather Watcher — Configuration Module
Loads settings from environment variables and defines project-wide defaults.
"""

import os
import logging
from pathlib import Path
from dotenv import load_dotenv

# ── Load .env ────────────────────────────────────────────────────────────────
BASE_DIR = Path(__file__).resolve().parent.parent
# Try loading from CWD first (where the user runs the script), then from BASE_DIR
load_dotenv()                        # auto-searches from CWD upward
load_dotenv(BASE_DIR / ".env")       # explicit fallback

# ── OpenWeatherMap API ───────────────────────────────────────────────────────
OPENWEATHER_API_KEY = os.getenv("OPENWEATHER_API_KEY", "")
OPENWEATHER_BASE_URL = "https://api.openweathermap.org/data/2.5/weather"

# ── Weather Provider ─────────────────────────────────────────────────────────
# Options: "open_meteo" (free, no key) or "openweathermap" (requires API key)
WEATHER_PROVIDER = os.getenv("WEATHER_PROVIDER", "open_meteo")

# ── Cities to Track ──────────────────────────────────────────────────────────
DEFAULT_CITIES = [
    "New York",
    "London",
    "Tokyo",
    "Mumbai",
    "Sydney",
]

# ── Database ─────────────────────────────────────────────────────────────────
DB_PATH = BASE_DIR / "weather_watcher.db"

# ── Scheduler ────────────────────────────────────────────────────────────────
FETCH_INTERVAL_MINUTES = 30          # how often the scheduler fetches data

# ── API Client ───────────────────────────────────────────────────────────────
REQUEST_TIMEOUT_SECONDS = 10
MAX_RETRIES = 3

# ── Data Quality Thresholds ──────────────────────────────────────────────────
TEMP_MIN_C = -90.0
TEMP_MAX_C = 60.0
HUMIDITY_MIN = 0
HUMIDITY_MAX = 100
PRESSURE_MIN_HPA = 870
PRESSURE_MAX_HPA = 1085
FRESHNESS_THRESHOLD_MINUTES = 60     # data older than this is "stale"

# ── Logging ──────────────────────────────────────────────────────────────────
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()
LOG_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)-20s | %(message)s"

logging.basicConfig(level=LOG_LEVEL, format=LOG_FORMAT)
logger = logging.getLogger("weather_watcher")
