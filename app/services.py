"""Business logic for symptom logging, timeline retrieval, and provider insights."""

from collections import defaultdict
from datetime import datetime, timedelta, timezone
import sqlite3
from typing import Any

from app import repository
from app.config import TREND_WINDOW_DAYS
from app.models import SymptomLog
from app.validators import (
    format_utc_timestamp,
    validate_patient_id,
    validate_symptom_payload,
)


def _generate_unique_timestamp(
    conn: sqlite3.Connection,
    patient_id: str,
    base_dt: datetime,
) -> str:
    """Return a unique UTC timestamp string for a patient, bumping by 1us if needed."""
    candidate = base_dt
    while True:
        formatted = format_utc_timestamp(candidate)
        if not repository.timestamp_exists_for_patient(conn, patient_id, formatted):
            return formatted
        candidate += timedelta(microseconds=1)


def record_symptom(
    conn: sqlite3.Connection,
    payload: Any,
    *,
    now: datetime | None = None,
) -> SymptomLog:
    """Validate and persist a new symptom log for a patient."""
    validated = validate_symptom_payload(payload)
    current_dt = now or datetime.now(timezone.utc)
    created_at = format_utc_timestamp(current_dt)

    if validated.timestamp is not None:
        effective_timestamp = validated.timestamp
    else:
        effective_timestamp = _generate_unique_timestamp(
            conn,
            validated.patient_id,
            current_dt,
        )

    return repository.insert_symptom_log(
        conn,
        patient_id=validated.patient_id,
        symptom_description=validated.symptom_description,
        severity=validated.severity,
        timestamp=effective_timestamp,
        created_at=created_at,
    )


def fetch_patient_logs(conn: sqlite3.Connection, raw_patient_id: str) -> list[SymptomLog]:
    """Validate patient_id and return all symptom logs sorted ascending by timestamp."""
    patient_id = validate_patient_id(raw_patient_id)
    return repository.get_logs_by_patient(conn, patient_id)


def _compute_trend_direction(window_logs: list[SymptomLog]) -> str:
    """Compare recent half of logs to earlier half to indicate severity direction."""
    if len(window_logs) < 2:
        return "insufficient_data"

    midpoint = len(window_logs) // 2
    earlier = window_logs[:midpoint]
    recent = window_logs[midpoint:]

    earlier_avg = sum(item.severity for item in earlier) / len(earlier)
    recent_avg = sum(item.severity for item in recent) / len(recent)
    delta = recent_avg - earlier_avg

    if delta >= 0.75:
        return "worsening"
    if delta <= -0.75:
        return "improving"
    return "stable"


def compute_thirty_day_trends(
    conn: sqlite3.Connection,
    raw_patient_id: str,
    *,
    reference_time: datetime | None = None,
) -> dict[str, Any]:
    """Compute daily average severity over the last 30 days and summary insights."""
    patient_id = validate_patient_id(raw_patient_id)
    now_utc = (reference_time or datetime.now(timezone.utc)).astimezone(timezone.utc)
    end_date = now_utc.date()
    start_date = end_date - timedelta(days=TREND_WINDOW_DAYS - 1)

    start_dt = datetime.combine(start_date, datetime.min.time(), tzinfo=timezone.utc)
    end_dt = datetime.combine(end_date, datetime.max.time(), tzinfo=timezone.utc)

    all_logs = repository.get_logs_by_patient(conn, patient_id)
    window_logs = repository.get_logs_in_window(
        conn,
        patient_id,
        format_utc_timestamp(start_dt),
        format_utc_timestamp(end_dt),
    )

    buckets: dict[str, list[int]] = defaultdict(list)
    for log in window_logs:
        day_key = log.timestamp[:10]
        buckets[day_key].append(log.severity)

    daily_series: list[dict[str, Any]] = []
    for offset in range(TREND_WINDOW_DAYS):
        day = (start_date + timedelta(days=offset)).isoformat()
        severities = buckets.get(day, [])
        if severities:
            daily_series.append(
                {
                    "date": day,
                    "average_severity": round(sum(severities) / len(severities), 2),
                    "log_count": len(severities),
                    "min_severity": min(severities),
                    "max_severity": max(severities),
                }
            )
        else:
            daily_series.append(
                {
                    "date": day,
                    "average_severity": None,
                    "log_count": 0,
                    "min_severity": None,
                    "max_severity": None,
                }
            )

    if window_logs:
        avg_30d = round(sum(item.severity for item in window_logs) / len(window_logs), 2)
        peak_30d = max(item.severity for item in window_logs)
    else:
        avg_30d = None
        peak_30d = None

    return {
        "patient_id": patient_id,
        "window_days": TREND_WINDOW_DAYS,
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "daily_series": daily_series,
        "summary": {
            "total_logs": len(all_logs),
            "logs_last_30_days": len(window_logs),
            "average_severity_30d": avg_30d,
            "peak_severity_30d": peak_30d,
            "latest_log": all_logs[-1].to_dict() if all_logs else None,
            "trend": _compute_trend_direction(window_logs),
        },
    }


def seed_demo_patient(
    conn: sqlite3.Connection,
    patient_id: str = "PAT-DEMO-01",
    *,
    reference_time: datetime | None = None,
) -> list[SymptomLog]:
    """Populate realistic sample symptom logs across the last 30 days if none exist."""
    validated_id = validate_patient_id(patient_id)
    existing = repository.get_logs_by_patient(conn, validated_id)
    if existing:
        return existing

    now_utc = (reference_time or datetime.now(timezone.utc)).astimezone(timezone.utc)
    base_midnight = datetime.combine(now_utc.date(), datetime.min.time(), tzinfo=timezone.utc)

    samples = [
        (26, 9, 0, "Morning tension headache and mild fatigue", 4),
        (22, 14, 30, "Persistent headache behind left eye with light sensitivity", 7),
        (22, 21, 15, "Headache easing after rest, mild neck stiffness", 5),
        (17, 10, 45, "Dull frontal headache and trouble concentrating", 6),
        (12, 8, 20, "Woke up with severe migraine and nausea", 8),
        (12, 19, 0, "Migraine subsided, lingering fatigue", 4),
        (8, 13, 10, "Mild intermittent headache after screen time", 3),
        (5, 16, 40, "Moderate pressure in temples during afternoon", 5),
        (2, 9, 15, "Slight headache on waking, resolved by midday", 2),
        (0, 8, 30, "Feeling clear-headed with very mild neck tension", 2),
    ]

    created: list[SymptomLog] = []
    for days_ago, hour, minute, description, severity in samples:
        ts = base_midnight - timedelta(days=days_ago) + timedelta(hours=hour, minutes=minute)
        log = record_symptom(
            conn,
            {
                "patient_id": validated_id,
                "symptom_description": description,
                "severity": severity,
                "timestamp": format_utc_timestamp(ts),
            },
            now=now_utc,
        )
        created.append(log)

    return created
