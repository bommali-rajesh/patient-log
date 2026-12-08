"""HTTP routes for the HealthTrack API and frontend."""

from flask import Blueprint, current_app, jsonify, request, send_from_directory
from werkzeug.exceptions import BadRequest

from app import repository, services
from app.db import get_db
from app.repository import DuplicateTimestampError
from app.validators import ValidationError

api_bp = Blueprint("api", __name__)


def _handle_get_patient_logs(patient_id: str):
    """Shared handler to retrieve sorted symptom logs for a patient."""
    logs = services.fetch_patient_logs(get_db(), patient_id)
    return (
        jsonify(
            {
                "patient_id": logs[0].patient_id if logs else patient_id.strip(),
                "count": len(logs),
                "logs": [entry.to_dict() for entry in logs],
            }
        ),
        200,
    )


@api_bp.get("/")
def serve_frontend():
    """Serve the single-page HealthTrack web interface."""
    return send_from_directory(current_app.static_folder, "index.html")


@api_bp.get("/api/health")
def health_check():
    """Lightweight liveness check."""
    return jsonify({"status": "ok"}), 200


@api_bp.post("/api/symptoms")
def create_symptom():
    """Submit and validate a new patient symptom log."""
    try:
        payload = request.get_json(force=False, silent=False)
    except BadRequest:
        return (
            jsonify(
                {
                    "error": "Invalid or missing JSON payload.",
                    "field": None,
                }
            ),
            400,
        )

    if payload is None:
        return (
            jsonify(
                {
                    "error": "Request body must contain valid JSON.",
                    "field": None,
                }
            ),
            400,
        )

    created = services.record_symptom(get_db(), payload)
    return (
        jsonify(
            {
                "message": "Symptom log recorded successfully.",
                "data": created.to_dict(),
            }
        ),
        201,
    )


@api_bp.get("/api/patients/<patient_id>/symptoms")
def get_patient_symptoms(patient_id: str):
    """Retrieve all symptom logs for a patient in ascending timestamp order."""
    return _handle_get_patient_logs(patient_id)


@api_bp.get("/api/symptoms")
def get_symptoms_by_query():
    """Retrieve all symptom logs for ?patient_id=<id> in ascending timestamp order."""
    patient_id = request.args.get("patient_id")
    if patient_id is None:
        raise ValidationError(
            "Query parameter 'patient_id' is required.",
            field="patient_id",
        )
    return _handle_get_patient_logs(patient_id)


@api_bp.get("/api/patients/<patient_id>/trends")
def get_patient_trends(patient_id: str):
    """Return 30-day daily average severity series and provider summary insights."""
    trends = services.compute_thirty_day_trends(get_db(), patient_id)
    return jsonify(trends), 200


@api_bp.get("/api/patients")
def list_patients():
    """List patients with recorded symptom logs."""
    patients = repository.list_patients(get_db())
    return jsonify({"patients": patients}), 200


@api_bp.post("/api/demo/seed")
def seed_demo():
    """Seed realistic sample logs for demo exploration."""
    payload = request.get_json(silent=True) or {}
    patient_id = payload.get("patient_id", "PAT-DEMO-01")
    seeded = services.seed_demo_patient(get_db(), patient_id=patient_id)
    return (
        jsonify(
            {
                "message": f"Sample data ready for patient '{seeded[0].patient_id}'.",
                "patient_id": seeded[0].patient_id,
                "count": len(seeded),
            }
        ),
        200,
    )


@api_bp.errorhandler(ValidationError)
def handle_validation_error(err: ValidationError):
    """Return structured 400 responses for input validation failures."""
    return jsonify({"error": err.message, "field": err.field}), 400


@api_bp.errorhandler(DuplicateTimestampError)
def handle_duplicate_timestamp(err: DuplicateTimestampError):
    """Return structured 409 responses when a patient timestamp already exists."""
    return jsonify({"error": str(err), "field": "timestamp"}), 409
