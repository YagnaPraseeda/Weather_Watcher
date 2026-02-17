"""
Data quality checks for weather records.
Validates ranges, nulls, and freshness, and logs results to ``quality_log``.
"""

from datetime import datetime, timezone, timedelta
from db.connection import get_connection
from config.settings import (
    TEMP_MIN_C, TEMP_MAX_C,
    HUMIDITY_MIN, HUMIDITY_MAX,
    PRESSURE_MIN_HPA, PRESSURE_MAX_HPA,
    FRESHNESS_THRESHOLD_MINUTES,
    logger,
)

_REQUIRED_FIELDS = ["city", "temperature_c", "humidity", "pressure", "weather_main"]

_LOG_SQL = """
INSERT INTO quality_log (record_id, city, check_name, status, details)
VALUES (?, ?, ?, ?, ?)
"""


# ── Individual Checks ────────────────────────────────────────────────────────

def _check_nulls(record: dict) -> list[dict]:
    """Ensure required fields are not None."""
    issues = []
    for field in _REQUIRED_FIELDS:
        status = "PASS" if record.get(field) is not None else "FAIL"
        issues.append({
            "check_name": f"null_check.{field}",
            "status": status,
            "details": None if status == "PASS" else f"{field} is null",
        })
    return issues


def _check_ranges(record: dict) -> list[dict]:
    """Validate numeric fields are within physically plausible ranges."""
    checks = []

    temp = record.get("temperature_c")
    if temp is not None:
        ok = TEMP_MIN_C <= temp <= TEMP_MAX_C
        checks.append({
            "check_name": "range_check.temperature_c",
            "status": "PASS" if ok else "FAIL",
            "details": None if ok else f"temperature_c={temp} out of [{TEMP_MIN_C}, {TEMP_MAX_C}]",
        })

    hum = record.get("humidity")
    if hum is not None:
        ok = HUMIDITY_MIN <= hum <= HUMIDITY_MAX
        checks.append({
            "check_name": "range_check.humidity",
            "status": "PASS" if ok else "FAIL",
            "details": None if ok else f"humidity={hum} out of [{HUMIDITY_MIN}, {HUMIDITY_MAX}]",
        })

    pres = record.get("pressure")
    if pres is not None:
        ok = PRESSURE_MIN_HPA <= pres <= PRESSURE_MAX_HPA
        checks.append({
            "check_name": "range_check.pressure",
            "status": "PASS" if ok else "FAIL",
            "details": None if ok else f"pressure={pres} out of [{PRESSURE_MIN_HPA}, {PRESSURE_MAX_HPA}]",
        })

    return checks


def _check_freshness(record: dict) -> list[dict]:
    """Warn if ``fetched_at`` is older than the configured threshold."""
    fetched = record.get("fetched_at")
    if fetched is None:
        return [{"check_name": "freshness_check", "status": "FAIL", "details": "fetched_at is null"}]

    try:
        ts = datetime.fromisoformat(fetched)
        age = datetime.now(timezone.utc) - ts
        threshold = timedelta(minutes=FRESHNESS_THRESHOLD_MINUTES)
        ok = age <= threshold
        return [{
            "check_name": "freshness_check",
            "status": "PASS" if ok else "WARN",
            "details": None if ok else f"Data is {age} old (threshold {threshold})",
        }]
    except (ValueError, TypeError) as exc:
        return [{"check_name": "freshness_check", "status": "FAIL", "details": str(exc)}]


# ── Public API ───────────────────────────────────────────────────────────────

def run_quality_checks(records: list[dict], record_ids: list[int] = None) -> dict:
    """
    Run all quality checks on *records* and persist results to
    ``quality_log``.

    Parameters
    ----------
    records : list[dict]
        Transformed weather records.
    record_ids : list[int], optional
        Corresponding ``weather_data.id`` values (for FK logging).

    Returns
    -------
    dict
        Summary with ``total``, ``passed``, ``failed``, ``warned`` counts.
    """
    record_ids = record_ids or [None] * len(records)
    all_issues: list[dict] = []

    for rec, rid in zip(records, record_ids):
        issues = _check_nulls(rec) + _check_ranges(rec) + _check_freshness(rec)
        for issue in issues:
            issue["record_id"] = rid
            issue["city"] = rec.get("city", "?")
        all_issues.extend(issues)

    # Persist to quality_log
    with get_connection() as conn:
        conn.executemany(
            _LOG_SQL,
            [(i["record_id"], i["city"], i["check_name"], i["status"], i["details"])
             for i in all_issues],
        )

    passed = sum(1 for i in all_issues if i["status"] == "PASS")
    failed = sum(1 for i in all_issues if i["status"] == "FAIL")
    warned = sum(1 for i in all_issues if i["status"] == "WARN")

    logger.info(
        "Quality checks complete — %d passed, %d failed, %d warnings",
        passed, failed, warned,
    )

    # Log individual failures
    for i in all_issues:
        if i["status"] == "FAIL":
            logger.warning("FAIL  %-30s  city=%-12s  %s", i["check_name"], i["city"], i["details"])

    return {"total": len(all_issues), "passed": passed, "failed": failed, "warned": warned}
