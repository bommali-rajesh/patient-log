"""Shared pytest fixtures for HealthTrack tests."""

from pathlib import Path
import sqlite3
import pytest

from app import create_app
from app.db import create_connection, init_schema


@pytest.fixture()
def db_path(tmp_path: Path) -> Path:
    """Return an isolated temporary SQLite database file path."""
    return tmp_path / "test_healthtrack.db"


@pytest.fixture()
def db_conn(db_path: Path) -> sqlite3.Connection:
    """Provide an initialized SQLite connection for repository/service tests."""
    conn = create_connection(db_path)
    init_schema(conn)
    yield conn
    conn.close()


@pytest.fixture()
def app(db_path: Path):
    """Create a Flask app configured against a temporary SQLite database."""
    flask_app = create_app(
        {
            "TESTING": True,
            "DATABASE_PATH": str(db_path),
        }
    )
    yield flask_app


@pytest.fixture()
def client(app):
    """Return a Flask test client."""
    return app.test_client()
