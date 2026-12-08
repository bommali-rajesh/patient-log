"""Data access layer for patient symptom logs."""

import sqlite3
from typing import Any

from app.models import SymptomLog


class DuplicateTimestampError(Exception):
    """Raised when a symptom log violates the per-patient unique timestamp rule."""


def _row_to_symptom_log(row: sqlite3.Row) -> SymptomLog:
    return SymptomLog(
        id=row["id"],
        patient_id=row["patient_id"],
        symptom_description=row["symptom_description"],
        severity=row["severity"],
        timestamp=row["timestamp"],
        created_at=row["created_at"],
    )


def insert_symptom_log(
    conn: sqlite3.Connection,
    *,
    patient_id: str,
    symptom_description: str,
    severity: int,
    timestamp: str,
    created_at: str,
) -> SymptomLog:
    """Insert a validated symptom log and return the stored record."""
    try:
        cursor = conn.execute(
            """
            INSERT INTO symptom_logs (
                patient_id,
                symptom_description,
                severity,
                timestamp,
                created_at
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (patient_id, symptom_description, severity, timestamp, created_at),
        )
        conn.commit()
    except sqlite3.IntegrityError as exc:
        conn.rollback()
        if "UNIQUE constraint failed" in str(exc):
            raise DuplicateTimestampError(
                f"A symptom log for patient '{patient_id}' already exists at '{timestamp}'."
            ) from exc
        raise

    row = conn.execute(
        """
        SELECT id, patient_id, symptom_description, severity, timestamp, created_at
        FROM symptom_logs
        WHERE id = ?
        """,
        (cursor.lastrowid,),
    ).fetchone()
    return _row_to_symptom_log(row)


def timestamp_exists_for_patient(
    conn: sqlite3.Connection,
    patient_id: str,
    timestamp: str,
) -> bool:
    """Return True if a log already exists for the given patient and timestamp."""
    row = conn.execute(
        """
        SELECT 1
        FROM symptom_logs
        WHERE patient_id = ? AND timestamp = ?
        LIMIT 1
        """,
        (patient_id, timestamp),
    ).fetchone()
    return row is not None


def get_logs_by_patient(conn: sqlite3.Connection, patient_id: str) -> list[SymptomLog]:
    """Retrieve all symptom logs for a patient sorted ascending by timestamp."""
    rows = conn.execute(
        """
        SELECT id, patient_id, symptom_description, severity, timestamp, created_at
        FROM symptom_logs
        WHERE patient_id = ?
        ORDER BY timestamp ASC, id ASC
        """,
        (patient_id,),
    ).fetchall()
    return [_row_to_symptom_log(row) for row in rows]


def get_logs_in_window(
    conn: sqlite3.Connection,
    patient_id: str,
    start_timestamp: str,
    end_timestamp: str,
) -> list[SymptomLog]:
    """Retrieve symptom logs for a patient within an inclusive UTC timestamp window."""
    rows = conn.execute(
        """
        SELECT id, patient_id, symptom_description, severity, timestamp, created_at
        FROM symptom_logs
        WHERE patient_id = ? AND timestamp >= ? AND timestamp <= ?
        ORDER BY timestamp ASC, id ASC
        """,
        (patient_id, start_timestamp, end_timestamp),
    ).fetchall()
    return [_row_to_symptom_log(row) for row in rows]


def list_patients(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    """List known patient IDs with their log counts and most recent timestamp."""
    rows = conn.execute(
        """
        SELECT
            patient_id,
            COUNT(*) AS log_count,
            MAX(timestamp) AS last_logged_at
        FROM symptom_logs
        GROUP BY patient_id
        ORDER BY last_logged_at DESC, patient_id ASC
        """
    ).fetchall()
    return [
        {
            "patient_id": row["patient_id"],
            "log_count": row["log_count"],
            "last_logged_at": row["last_logged_at"],
        }
        for row in rows
    ]
