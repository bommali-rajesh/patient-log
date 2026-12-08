"""Application configuration constants and defaults."""

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = BASE_DIR / "data" / "healthtrack.db"

MIN_SEVERITY = 1
MAX_SEVERITY = 10
MAX_PATIENT_ID_LENGTH = 64
MAX_SYMPTOM_DESCRIPTION_LENGTH = 500
TREND_WINDOW_DAYS = 30
TIMESTAMP_FORMAT = "%Y-%m-%dT%H:%M:%S.%fZ"
