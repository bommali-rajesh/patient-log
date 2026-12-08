"""Domain models for HealthTrack."""

from dataclasses import asdict, dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class SymptomLog:
    """Represents a single patient symptom log record."""

    id: int
    patient_id: str
    symptom_description: str
    severity: int
    timestamp: str
    created_at: str

    def to_dict(self) -> dict[str, Any]:
        """Serialize the symptom log to a JSON-compatible dictionary."""
        return asdict(self)
