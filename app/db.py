"""SQLite database initialization and connection management."""

from pathlib import Path
import sqlite3
from flask import current_app, g

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS symptom_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id TEXT NOT NULL,
    symptom_description TEXT NOT NULL,
    severity INTEGER NOT NULL CHECK (severity >= 1 AND severity <= 10),
    timestamp TEXT NOT NULL,
    created_at TEXT NOT NULL,
    UNIQUE (patient_id, timestamp)
);

CREATE INDEX IF NOT EXISTS idx_symptom_logs_patient_ts
    ON symptom_logs (patient_id, timestamp ASC);
"""


def create_connection(db_path: str | Path) -> sqlite3.Connection:
    """Create a configured SQLite connection."""
    path_str = str(db_path)
    if path_str != ":memory:":
        Path(path_str).parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(path_str)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_schema(conn: sqlite3.Connection) -> None:
    """Initialize required database tables and indexes."""
    conn.executescript(SCHEMA_SQL)
    conn.commit()


def init_db(db_path: str | Path) -> None:
    """Ensure the database file and schema exist at the given path."""
    conn = create_connection(db_path)
    try:
        init_schema(conn)
    finally:
        conn.close()


def get_db() -> sqlite3.Connection:
    """Return the per-request SQLite connection from Flask's app context."""
    if "db_conn" not in g:
        g.db_conn = create_connection(current_app.config["DATABASE_PATH"])
    return g.db_conn


def close_db(_error: BaseException | None = None) -> None:
    """Close the per-request SQLite connection at teardown."""
    conn = g.pop("db_conn", None)
    if conn is not None:
        conn.close()
