# HealthTrack — Patient Symptom Tracker & Provider Insights

HealthTrack is a lightweight, full-stack web application that enables patients to log and track their symptoms over time and share clear visualizations and chronological histories with healthcare providers.

## Features

- **Symptom Data Model & Persistence (SQLite)**: Stores `patient_id`, `symptom_description`, `severity` (1–10), `timestamp`, and `created_at` with database-level `CHECK` constraints and per-patient unique timestamp enforcement (`UNIQUE(patient_id, timestamp)`).
- **Validated Symptom Submission API**: `POST /api/symptoms` validates non-empty symptom descriptions, strict integer severity bounds (`1`–`10`), valid `patient_id` format, and optional ISO-8601 timestamps.
- **Chronological Retrieval**: `GET /api/patients/<patient_id>/symptoms` (and `GET /api/symptoms?patient_id=...`) returns all logs for a patient sorted in ascending order by timestamp.
- **30-Day Severity Trend Visualization & Provider Insights**: `GET /api/patients/<patient_id>/trends` computes daily average severity over the last 30 days alongside KPI summaries (total logs, 30-day average, 30-day peak, and trend direction), rendered in an interactive SVG line chart with hover tooltips.
- **User-Friendly Clinical Interface**: Responsive frontend for entering symptoms (1–10 slider + quick buttons, optional custom backdated timestamp), viewing the symptom table with the latest entries at the bottom, handling network/server errors gracefully with retry controls, loading sample data, and exporting logs to CSV.

---

## Project Structure

```text
healthtrack/
├── README.md
├── requirements.txt
├── run.py                  # Local development server entry point
├── app/
│   ├── __init__.py         # Flask app factory & global JSON error handlers
│   ├── config.py           # Configuration constants & validation limits
│   ├── db.py               # SQLite connection lifecycle & schema initialization
│   ├── models.py           # SymptomLog dataclass & serialization
│   ├── validators.py       # Input validation & UTC ISO-8601 normalization
│   ├── repository.py       # Parameterized SQLite queries & uniqueness handling
│   ├── services.py         # Business logic, unique timestamps, 30-day trend math
│   ├── routes.py           # REST API endpoints & static UI serving
│   └── static/
│       ├── index.html      # Semantic HTML5 UI
│       ├── styles.css      # Responsive clinical stylesheet
│       └── app.js          # Form logic, error handling, table & SVG line chart
└── tests/
    ├── conftest.py         # Isolated temporary DB & test client fixtures
    ├── test_validators.py  # Validation & timestamp normalization unit tests
    ├── test_repository.py  # SQLite persistence, sorting & constraint tests
    └── test_api.py         # End-to-end API & 30-day trend integration tests
```

---

## Setup & Run Steps

### Prerequisites
- Python 3.10+ (tested on Python 3.13.7)

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Run the Application
```bash
python run.py
```
Then open your browser to:
`http://127.0.0.1:5000`

*(Optional environment variables: `HEALTHTRACK_HOST`, `HEALTHTRACK_PORT`, `HEALTHTRACK_DEBUG`.)*

### 3. Run the Automated Test Suite
```bash
pytest -v
```

---

## API Reference

| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/` | Serves the HealthTrack web interface |
| `GET` | `/api/health` | Health check (`{"status": "ok"}`) |
| `POST` | `/api/symptoms` | Submit a new symptom log (`patient_id`, `symptom_description`, `severity`, optional `timestamp`) |
| `GET` | `/api/patients/<patient_id>/symptoms` | Retrieve all logs for `<patient_id>` sorted ascending by `timestamp` |
| `GET` | `/api/symptoms?patient_id=<id>` | Query-parameter alias returning sorted logs for `<id>` |
| `GET` | `/api/patients/<patient_id>/trends` | 30-day daily average severity series & summary insights |
| `GET` | `/api/patients` | List patients with recorded logs |
| `POST` | `/api/demo/seed` | Populate 10 sample entries over the last 30 days for `PAT-DEMO-01` |

### Example `POST /api/symptoms` Request
```json
{
  "patient_id": "PAT-001",
  "symptom_description": "Persistent headache behind left eye",
  "severity": 7
}
```
- **201 Created** on success (`{"message": "Symptom log recorded successfully.", "data": {...}}`).
- **400 Bad Request** on invalid input (e.g., empty description, severity outside `1`–`10`, boolean/non-integer severity, malformed JSON).
- **409 Conflict** if an explicit `timestamp` collides with an existing log for the same `patient_id`.

---

## Key Technical Decisions

1. **Fixed-Width UTC ISO-8601 Timestamps (`%Y-%m-%dT%H:%M:%S.%fZ`)**:
   In SQLite `TEXT` comparisons, variable-width timestamps like `2026-12-06T09:00:00Z` vs. `2026-12-06T09:00:00.500Z` sort incorrectly because ASCII `'Z'` (`90`) > `'.'` (`46`). Normalizing every timestamp to fixed-width UTC with 6 microsecond digits guarantees that SQLite `ORDER BY timestamp ASC` is strictly identical to chronological order.
2. **Per-Patient Unique Timestamp Enforcement**:
   The `symptom_logs` table enforces `UNIQUE(patient_id, timestamp)` and indexes `(patient_id, timestamp ASC)`. When a caller omits `timestamp`, the service layer checks for collisions and advances by 1 microsecond if two requests land in the same system clock tick (common on Windows), guaranteeing unique timestamps even under rapid submissions. Explicit duplicate timestamps return `409 Conflict`.
3. **Defense-in-Depth Validation & Security**:
   - Python validators reject whitespace-only descriptions, over-length fields, booleans passed as integers (`isinstance(True, int)` is `True` in Python), and non-integer severities before reaching the DB.
   - SQLite `CHECK (severity >= 1 AND severity <= 10)` provides storage-layer enforcement.
   - All SQL queries use parameterized placeholders (`?`), and the frontend renders all dynamic content via `textContent` (avoiding `innerHTML` injection).
4. **Zero-CDN Interactive SVG Chart**:
   The 30-day average severity line chart is rendered natively with SVG and vanilla JavaScript so it works reliably offline, has zero third-party script dependencies, and provides accessible hover/focus tooltips.
5. **Layered Architecture**:
   Separating `validators.py`, `repository.py`, `services.py`, and `routes.py` keeps business rules and SQLite persistence independently testable without HTTP overhead.

---

## AI Usage

In accordance with the AI disclosure policy:
- **AI Tool Used**: Antigravity AI coding assistant (Gemini).
- **Parts Touched**: Assisted in scaffolding the Flask backend architecture (`app/`), frontend HTML/CSS/JS (`app/static/`), unit/integration test suite (`tests/`), and this `README.md`.
- **Verified & Changed**:
  - Verified all automated tests pass locally via `pytest -v` against isolated temporary SQLite databases.
  - Verified live HTTP endpoints, static UI rendering, and error handling responses by running the local server and probing endpoints end-to-end.
  - Explicitly addressed edge cases including fixed-width UTC timestamp formatting for SQLite lexicographical sorting, Python `bool` rejection in integer severity checks, and monotonic microsecond collision avoidance for rapid submissions.
