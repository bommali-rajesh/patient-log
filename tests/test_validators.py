"""Unit tests for input validation and timestamp normalization."""

import pytest

from app.validators import (
    ValidationError,
    validate_optional_timestamp,
    validate_patient_id,
    validate_severity,
    validate_symptom_description,
    validate_symptom_payload,
)


@pytest.mark.parametrize("valid_id", ["PAT-001", "patient_42", "p.1", "A"])
def test_validate_patient_id_accepts_valid_values(valid_id: str):
    assert validate_patient_id(f"  {valid_id}  ") == valid_id


@pytest.mark.parametrize("invalid_id", ["", "   ", None, 123, "../etc", "pat/1", "pat 1", "x" * 65])
def test_validate_patient_id_rejects_invalid_values(invalid_id):
    with pytest.raises(ValidationError):
        validate_patient_id(invalid_id)


def test_validate_symptom_description_trims_and_accepts():
    assert validate_symptom_description("  Mild dizziness  ") == "Mild dizziness"


@pytest.mark.parametrize("invalid_desc", ["", "   \n\t ", None, 42, "a" * 501])
def test_validate_symptom_description_rejects_invalid_values(invalid_desc):
    with pytest.raises(ValidationError):
        validate_symptom_description(invalid_desc)


@pytest.mark.parametrize("valid_severity", [1, 5, 10])
def test_validate_severity_accepts_boundaries(valid_severity: int):
    assert validate_severity(valid_severity) == valid_severity


@pytest.mark.parametrize("invalid_severity", [0, -1, 11, 5.5, "5", True, False, None])
def test_validate_severity_rejects_invalid_values(invalid_severity):
    with pytest.raises(ValidationError):
        validate_severity(invalid_severity)


def test_validate_optional_timestamp_normalizes_timezone_to_utc():
    normalized = validate_optional_timestamp("2026-12-06T14:30:00+05:30")
    assert normalized == "2026-12-06T09:00:00.000000Z"


def test_validate_optional_timestamp_accepts_z_suffix():
    assert validate_optional_timestamp("2026-12-06T09:00:00Z") == "2026-12-06T09:00:00.000000Z"


def test_validate_optional_timestamp_rejects_invalid_string():
    with pytest.raises(ValidationError):
        validate_optional_timestamp("not-a-timestamp")


def test_validate_symptom_payload_rejects_non_dict():
    with pytest.raises(ValidationError):
        validate_symptom_payload(["invalid"])
