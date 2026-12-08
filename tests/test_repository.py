"""Database repository tests for symptom storage, uniqueness, and sorting."""

import sqlite3
import pytest

from app import repository
from app.repository import DuplicateTimestampError


def test_store_and_retrieve_five_unique_timestamp_logs_sorted_ascending(db_conn):
    # Insert out of chronological order to verify ORDER BY timestamp ASC
    entries = [
        ("2026-12-05T18:00:00.000000Z", "Evening fatigue", 4),
        ("2026-12-01T08:00:00.000000Z", "Morning headache", 6),
        ("2026-12-03T12:30:00.000000Z", "Mild nausea", 3),
        ("2026-12-02T09:15:00.000000Z", "Dizziness on standing", 5),
        ("2026-12-06T07:45:00.000000Z", "Resolved headache, slight neck tension", 2),
    ]

    for ts, desc, sev in entries:
        repository.insert_symptom_log(
            db_conn,
            patient_id="PAT-100",
            symptom_description=desc,
            severity=sev,
            timestamp=ts,
            created_at=ts,
        )

    # Another patient's logs must stay isolated
    repository.insert_symptom_log(
        db_conn,
        patient_id="PAT-200",
        symptom_description="Unrelated cough",
        severity=3,
        timestamp="2026-12-04T10:00:00.000000Z",
        created_at="2026-12-04T10:00:00.000000Z",
    )

    retrieved = repository.get_logs_by_patient(db_conn, "PAT-100")
    assert len(retrieved) == 5

    timestamps = [item.timestamp for item in retrieved]
    assert len(set(timestamps)) == 5
    assert timestamps == sorted(timestamps)
    assert retrieved[0].symptom_description == "Morning headache"
    assert retrieved[-1].symptom_description == "Resolved headache, slight neck tension"


def test_duplicate_timestamp_for_same_patient_raises_error(db_conn):
    ts = "2026-12-06T09:00:00.000000Z"
    repository.insert_symptom_log(
        db_conn,
        patient_id="PAT-100",
        symptom_description="First entry",
        severity=4,
        timestamp=ts,
        created_at=ts,
    )

    with pytest.raises(DuplicateTimestampError):
        repository.insert_symptom_log(
            db_conn,
            patient_id="PAT-100",
            symptom_description="Duplicate timestamp entry",
            severity=5,
            timestamp=ts,
            created_at=ts,
        )

    # Same timestamp for a DIFFERENT patient is allowed
    other = repository.insert_symptom_log(
        db_conn,
        patient_id="PAT-200",
        symptom_description="Different patient same time",
        severity=5,
        timestamp=ts,
        created_at=ts,
    )
    assert other.patient_id == "PAT-200"


def test_database_check_constraint_rejects_out_of_range_severity(db_conn):
    with pytest.raises(sqlite3.IntegrityError):
        db_conn.execute(
            """
            INSERT INTO symptom_logs (
                patient_id, symptom_description, severity, timestamp, created_at
            )
            VALUES ('PAT-999', 'Invalid severity', 11, '2026-12-06T00:00:00.000000Z', '2026-12-06T00:00:00.000000Z')
            """
        )
