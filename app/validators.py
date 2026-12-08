"""Input validation and timestamp normalization for HealthTrack."""

from dataclasses import dataclass
from datetime import datetime, timezone
import re
from typing import Any

from app.config import (
    MAX_PATIENT_ID_LENGTH,
    MAX_SEVERITY,
    MAX_SYMPTOM_DESCRIPTION_LENGTH,
    MIN_SEVERITY,
    TIMESTAMP_FORMAT,
)

PATIENT_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")


class ValidationError(ValueError):
    """Raised when incoming payload or query parameters fail validation."""

    def __init__(self, message: str, field: str | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.field = field


@dataclass(frozen=True, slots=True)
class ValidatedSymptomInput:
    """Normalized and validated symptom entry payload."""

    patient_id: str
    symptom_description: str
    severity: int
    timestamp: str | None


def format_utc_timestamp(dt: datetime) -> str:
    """Format a datetime as a fixed-width UTC ISO-8601 string.

    Fixed-width formatting (YYYY-MM-DDTHH:MM:SS.ffffffZ) ensures that
    lexicographical sorting in SQLite matches exact chronological UTC order.
    """
    if dt.tzinfo is None:
        utc_dt = dt.replace(tzinfo=timezone.utc)
    else:
        utc_dt = dt.astimezone(timezone.utc)
    return utc_dt.strftime(TIMESTAMP_FORMAT)


def validate_patient_id(raw_patient_id: Any) -> str:
    """Validate and normalize a patient identifier."""
    if not isinstance(raw_patient_id, str):
        raise ValidationError("patient_id must be a non-empty string.", field="patient_id")

    patient_id = raw_patient_id.strip()
    if not patient_id:
        raise ValidationError("patient_id cannot be empty.", field="patient_id")

    if len(patient_id) > MAX_PATIENT_ID_LENGTH:
        raise ValidationError(
            f"patient_id cannot exceed {MAX_PATIENT_ID_LENGTH} characters.",
            field="patient_id",
        )

    if not PATIENT_ID_PATTERN.match(patient_id):
        raise ValidationError(
            "patient_id must start with an alphanumeric character and contain only "
            "letters, numbers, '.', '_', or '-'.",
            field="patient_id",
        )

    return patient_id


def validate_symptom_description(raw_description: Any) -> str:
    """Validate and normalize a symptom description."""
    if not isinstance(raw_description, str):
        raise ValidationError(
            "symptom_description must be a non-empty string.",
            field="symptom_description",
        )

    description = raw_description.strip()
    if not description:
        raise ValidationError(
            "symptom_description cannot be empty.",
            field="symptom_description",
        )

    if len(description) > MAX_SYMPTOM_DESCRIPTION_LENGTH:
        raise ValidationError(
            f"symptom_description cannot exceed {MAX_SYMPTOM_DESCRIPTION_LENGTH} characters.",
            field="symptom_description",
        )

    return description


def validate_severity(raw_severity: Any) -> int:
    """Validate that severity is an integer within 1..10 inclusive."""
    # Reject booleans explicitly because bool is a subclass of int in Python.
    if isinstance(raw_severity, bool) or not isinstance(raw_severity, int):
        raise ValidationError(
            f"severity must be an integer between {MIN_SEVERITY} and {MAX_SEVERITY}.",
            field="severity",
        )

    if raw_severity < MIN_SEVERITY or raw_severity > MAX_SEVERITY:
        raise ValidationError(
            f"severity must be between {MIN_SEVERITY} and {MAX_SEVERITY}.",
            field="severity",
        )

    return raw_severity


def validate_optional_timestamp(raw_timestamp: Any) -> str | None:
    """Validate and normalize an optional ISO-8601 timestamp to UTC."""
    if raw_timestamp is None:
        return None

    if not isinstance(raw_timestamp, str):
        raise ValidationError(
            "timestamp must be an ISO-8601 formatted string.",
            field="timestamp",
        )

    cleaned = raw_timestamp.strip()
    if not cleaned:
        return None

    normalized_input = f"{cleaned[:-1]}+00:00" if cleaned.endswith("Z") else cleaned
    try:
        parsed = datetime.fromisoformat(normalized_input)
    except ValueError as exc:
        raise ValidationError(
            "timestamp must be a valid ISO-8601 datetime (e.g., 2026-12-06T14:30:00Z).",
            field="timestamp",
        ) from exc

    return format_utc_timestamp(parsed)


def validate_symptom_payload(payload: Any) -> ValidatedSymptomInput:
    """Validate the complete JSON payload for creating a symptom log."""
    if not isinstance(payload, dict):
        raise ValidationError("Request body must be a JSON object.")

    patient_id = validate_patient_id(payload.get("patient_id"))
    symptom_description = validate_symptom_description(payload.get("symptom_description"))
    severity = validate_severity(payload.get("severity"))
    timestamp = validate_optional_timestamp(payload.get("timestamp"))

    return ValidatedSymptomInput(
        patient_id=patient_id,
        symptom_description=symptom_description,
        severity=severity,
        timestamp=timestamp,
    )
