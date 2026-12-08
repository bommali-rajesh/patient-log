"""Integration tests for HealthTrack HTTP API endpoints."""

from datetime import datetime, timedelta, timezone

from app.validators import format_utc_timestamp


def test_health_and_frontend_served(client):
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.get_json() == {"status": "ok"}

    page = client.get("/")
    assert page.status_code == 200
    assert b"HealthTrack" in page.data


def test_submit_and_retrieve_five_logs_sorted_ascending(client):
    submissions = [
        {
            "patient_id": "PAT-001",
            "symptom_description": "Day 4 migraine",
            "severity": 8,
            "timestamp": "2026-12-04T15:00:00Z",
        },
        {
            "patient_id": "PAT-001",
            "symptom_description": "Day 1 mild headache",
            "severity": 3,
            "timestamp": "2026-12-01T08:00:00Z",
        },
        {
            "patient_id": "PAT-001",
            "symptom_description": "Day 5 mild fatigue",
            "severity": 2,
            "timestamp": "2026-12-05T19:30:00Z",
        },
        {
            "patient_id": "PAT-001",
            "symptom_description": "Day 2 neck stiffness",
            "severity": 5,
            "timestamp": "2026-12-02T11:00:00Z",
        },
        {
            "patient_id": "PAT-001",
            "symptom_description": "Day 3 light sensitivity",
            "severity": 6,
            "timestamp": "2026-12-03T13:15:00Z",
        },
    ]

    for item in submissions:
        resp = client.post("/api/symptoms", json=item)
        assert resp.status_code == 201
        body = resp.get_json()
        assert body["message"] == "Symptom log recorded successfully."
        assert body["data"]["patient_id"] == "PAT-001"

    resp = client.get("/api/patients/PAT-001/symptoms")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["count"] == 5

    timestamps = [log["timestamp"] for log in data["logs"]]
    assert len(set(timestamps)) == 5
    assert timestamps == sorted(timestamps)
    assert [log["symptom_description"] for log in data["logs"]] == [
        "Day 1 mild headache",
        "Day 2 neck stiffness",
        "Day 3 light sensitivity",
        "Day 4 migraine",
        "Day 5 mild fatigue",
    ]

    # Query-parameter endpoint returns identical sorted results
    query_resp = client.get("/api/symptoms?patient_id=PAT-001")
    assert query_resp.status_code == 200
    assert query_resp.get_json() == data


def test_rapid_auto_timestamps_remain_unique(client):
    for idx in range(5):
        resp = client.post(
            "/api/symptoms",
            json={
                "patient_id": "PAT-RAPID",
                "symptom_description": f"Rapid check #{idx + 1}",
                "severity": (idx % 10) + 1,
            },
        )
        assert resp.status_code == 201

    logs = client.get("/api/patients/PAT-RAPID/symptoms").get_json()["logs"]
    assert len(logs) == 5
    timestamps = [log["timestamp"] for log in logs]
    assert len(set(timestamps)) == 5
    assert timestamps == sorted(timestamps)


def test_submit_validation_errors(client):
    # Empty description
    resp = client.post(
        "/api/symptoms",
        json={"patient_id": "PAT-001", "symptom_description": "   ", "severity": 5},
    )
    assert resp.status_code == 400
    assert "empty" in resp.get_json()["error"].lower()

    # Severity below 1
    resp = client.post(
        "/api/symptoms",
        json={"patient_id": "PAT-001", "symptom_description": "Cough", "severity": 0},
    )
    assert resp.status_code == 400
    assert "severity" in resp.get_json()["error"].lower()

    # Severity above 10
    resp = client.post(
        "/api/symptoms",
        json={"patient_id": "PAT-001", "symptom_description": "Cough", "severity": 11},
    )
    assert resp.status_code == 400
    assert "severity" in resp.get_json()["error"].lower()

    # Boolean severity
    resp = client.post(
        "/api/symptoms",
        json={"patient_id": "PAT-001", "symptom_description": "Cough", "severity": True},
    )
    assert resp.status_code == 400

    # Malformed JSON
    resp = client.post(
        "/api/symptoms",
        data="{not-json",
        content_type="application/json",
    )
    assert resp.status_code == 400


def test_duplicate_explicit_timestamp_returns_409(client):
    payload = {
        "patient_id": "PAT-DUP",
        "symptom_description": "Fever",
        "severity": 7,
        "timestamp": "2026-12-06T10:00:00Z",
    }
    first = client.post("/api/symptoms", json=payload)
    assert first.status_code == 201

    second = client.post("/api/symptoms", json=payload)
    assert second.status_code == 409
    assert "already exists" in second.get_json()["error"].lower()


def test_thirty_day_trends_averages_and_excludes_older_logs(app, client):
    ref_now = datetime.now(timezone.utc)
    today_date = ref_now.date()
    today_morning = datetime.combine(today_date, datetime.min.time(), tzinfo=timezone.utc) + timedelta(hours=8)
    today_evening = today_morning + timedelta(hours=10)
    ten_days_ago = today_morning - timedelta(days=10)
    forty_days_ago = today_morning - timedelta(days=40)

    entries = [
        (forty_days_ago, "Old episode outside 30d window", 10),
        (ten_days_ago, "Moderate episode", 6),
        (today_morning, "Morning soreness", 4),
        (today_evening, "Evening soreness", 2),
    ]
    for ts, desc, sev in entries:
        resp = client.post(
            "/api/symptoms",
            json={
                "patient_id": "PAT-TREND",
                "symptom_description": desc,
                "severity": sev,
                "timestamp": format_utc_timestamp(ts),
            },
        )
        assert resp.status_code == 201

    trends = client.get("/api/patients/PAT-TREND/trends").get_json()
    assert trends["window_days"] == 30
    assert len(trends["daily_series"]) == 30

    summary = trends["summary"]
    assert summary["total_logs"] == 4
    assert summary["logs_last_30_days"] == 3
    # Average of [6, 4, 2] = 4.0 (40-day-old 10 is excluded)
    assert summary["average_severity_30d"] == 4.0
    assert summary["peak_severity_30d"] == 6
    assert summary["trend"] == "improving"

    today_bucket = next(
        d for d in trends["daily_series"] if d["date"] == today_date.isoformat()
    )
    assert today_bucket["average_severity"] == 3.0
    assert today_bucket["log_count"] == 2


def test_seed_demo_endpoint_and_patient_listing(client):
    seed_resp = client.post("/api/demo/seed", json={"patient_id": "PAT-DEMO-01"})
    assert seed_resp.status_code == 200
    assert seed_resp.get_json()["count"] == 10

    # Idempotent re-seed does not duplicate rows
    second_seed = client.post("/api/demo/seed", json={"patient_id": "PAT-DEMO-01"})
    assert second_seed.status_code == 200
    assert second_seed.get_json()["count"] == 10

    patients_resp = client.get("/api/patients").get_json()
    assert any(p["patient_id"] == "PAT-DEMO-01" and p["log_count"] == 10 for p in patients_resp["patients"])


def test_missing_query_param_and_404_return_json(client):
    missing_q = client.get("/api/symptoms")
    assert missing_q.status_code == 400
    assert "patient_id" in missing_q.get_json()["error"]

    not_found = client.get("/api/does-not-exist")
    assert not_found.status_code == 404
    assert "error" in not_found.get_json()
