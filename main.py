"""
Weather Watcher — CLI entry-point and scheduler.

Usage
-----
    python main.py init-db                     Initialise / reset the database
    python main.py fetch                       Run a single ETL cycle
    python main.py fetch --cities London,Tokyo Fetch specific cities only
    python main.py schedule                    Run ETL on a timed loop
    python main.py report --latest             Latest readings for all cities
    python main.py report --summary London     7-day summary for a city
    python main.py report --trend Tokyo        Temperature trend for a city
    python main.py report --compare            Side-by-side city comparison
    python main.py report --quality            Data quality summary
"""

import argparse
import sys
import time

import schedule as sched_lib         # 'schedule' package

from config.settings import DEFAULT_CITIES, FETCH_INTERVAL_MINUTES, WEATHER_PROVIDER, logger
from db.models import init_db
from etl.extract import extract
from etl.transform import transform
from etl.load import load
from quality.checks import run_quality_checks
from analysis.reports import (
    get_latest_weather,
    get_city_summary,
    get_all_cities_comparison,
    get_temperature_trend,
    get_quality_summary,
)


# ── ETL Orchestrator ─────────────────────────────────────────────────────────

def run_etl(cities: list[str] = None, provider: str = None):
    """Execute one full Extract -> Transform -> Load -> Quality-check cycle."""
    cities = cities or DEFAULT_CITIES
    provider = provider or WEATHER_PROVIDER
    logger.info("=== Starting ETL cycle for %d cities (provider: %s) ===", len(cities), provider)

    # Extract
    raw_records = extract(cities, provider=provider)
    if not raw_records:
        logger.warning("No data extracted — skipping transform & load.")
        return

    # Transform
    clean_records = transform(raw_records)

    # Load
    inserted = load(clean_records)

    # Quality checks
    quality = run_quality_checks(clean_records)

    logger.info(
        "═══ ETL cycle complete — %d loaded, quality: %d pass / %d fail / %d warn ═══",
        inserted, quality["passed"], quality["failed"], quality["warned"],
    )


# ── CLI ──────────────────────────────────────────────────────────────────────

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="weather_watcher",
        description="Weather Watcher — a data-engineering pipeline for weather data.",
    )
    sub = parser.add_subparsers(dest="command")

    # init-db
    sub.add_parser("init-db", help="Create / reset database tables and indexes.")

    # fetch
    fetch_p = sub.add_parser("fetch", help="Run a single ETL cycle.")
    fetch_p.add_argument(
        "--cities",
        type=lambda s: [c.strip() for c in s.split(",")],
        default=None,
        help="Comma-separated list of cities (default: config cities).",
    )
    fetch_p.add_argument(
        "--provider",
        choices=["open_meteo", "openweathermap"],
        default=None,
        help="Weather API provider (default: from config, currently open_meteo).",
    )

    # schedule
    sched_p = sub.add_parser("schedule", help="Run ETL on a recurring loop.")
    sched_p.add_argument(
        "--interval",
        type=int,
        default=FETCH_INTERVAL_MINUTES,
        help=f"Minutes between fetches (default: {FETCH_INTERVAL_MINUTES}).",
    )

    # report
    report_p = sub.add_parser("report", help="Print analysis reports.")
    report_p.add_argument("--latest", nargs="?", const="__all__", default=None,
                          metavar="CITY", help="Latest weather (optionally for one city).")
    report_p.add_argument("--summary", metavar="CITY", help="N-day summary for a city.")
    report_p.add_argument("--trend", metavar="CITY", help="Temperature trend for a city.")
    report_p.add_argument("--days", type=int, default=7, help="Number of days for summary/trend.")
    report_p.add_argument("--compare", action="store_true", help="Side-by-side city comparison.")
    report_p.add_argument("--quality", action="store_true", help="Data quality summary.")

    return parser


def main():
    parser = build_parser()
    args = parser.parse_args()

    if args.command is None:
        parser.print_help()
        sys.exit(0)

    # ── init-db ──────────────────────────────────────────────────────────
    if args.command == "init-db":
        init_db()
        print("[OK] Database initialised successfully.")

    # ── fetch ────────────────────────────────────────────────────────────
    elif args.command == "fetch":
        run_etl(args.cities, provider=args.provider)

    # ── schedule ─────────────────────────────────────────────────────────
    elif args.command == "schedule":
        interval = args.interval
        logger.info("Scheduler started — fetching every %d minutes.  Press Ctrl+C to stop.", interval)
        run_etl()                         # run immediately once
        sched_lib.every(interval).minutes.do(run_etl)
        try:
            while True:
                sched_lib.run_pending()
                time.sleep(1)
        except KeyboardInterrupt:
            logger.info("Scheduler stopped.")

    # ── report ───────────────────────────────────────────────────────────
    elif args.command == "report":
        produced = False

        if args.latest is not None:
            city = None if args.latest == "__all__" else args.latest
            get_latest_weather(city)
            produced = True

        if args.summary:
            get_city_summary(args.summary, args.days)
            produced = True

        if args.trend:
            get_temperature_trend(args.trend, args.days)
            produced = True

        if args.compare:
            get_all_cities_comparison()
            produced = True

        if args.quality:
            get_quality_summary()
            produced = True

        if not produced:
            print("Specify at least one report flag.  Use --help for options.")


if __name__ == "__main__":
    main()
