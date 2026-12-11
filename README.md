# HealthTrack — Patient Symptom Tracker & Provider Insights

HealthTrack is a lightweight, full-stack web application that enables patients to log and track their symptoms over time and share clear chronological histories, summary metrics, and 30-day severity trends with healthcare providers.

---

## Requirements Coverage

| Priority | Requirement | Implementation | Verified By |
| --- | --- | --- | --- |
| **Must** | Data model (`patient_id`, `symptom_description`, `severity` 1–10, `timestamp`) storing 5+ logs with unique timestamps | `symptom_logs` table in `app/db.py` (`CHECK`, `UNIQUE(patient_id, timestamp)`), `SymptomLog` in `app/models.py` | `tests/test_repository.py`, `test_rapid_auto_timestamps_remain_unique` |
| **Must** | API endpoint to submit entries & validate non-empty description and severity `1–10` | `POST /api/symptoms` (`app/routes.py`) + `validate_symptom_payload` (`app/validators.py`) | `tests/test_validators.py`, `test_submit_validation_errors` |
| **Must** | Retrieve all logs for a patient sorted ascending by timestamp | `GET /api/patients/<patient_id>/symptoms` & `GET /api/symptoms?patient_id=...` (`ORDER BY timestamp ASC, id ASC`) | `test_submit_and_retrieve_five_logs_sorted_ascending` |
| **Should** | Front-end to input symptoms & display table with latest entries at the bottom | `app/static/index.html` + `renderTable` in `app/static/app.js` | Manual UI walkthrough & `GET /` smoke test |
| **Should** | Front-end error handling for network issues & server errors | `apiRequest`, `handleSymptomSubmit`, & `showBanner` with Retry in `app/static/app.js` | Manual offline/validation UI verification |
| **Could** | Line chart of average symptom severity over the last 30 days | `GET /api/patients/<patient_id>/trends` (`compute_thirty_day_trends`) + native SVG chart (`renderTrendChart`) | `test_thirty_day_trends_averages_and_excludes_older_logs` |

---

## Project Structure

```text
healthtrack/
├── .gitignore
├── README.md
├── requirements.txt
├── run.py                  # Local development server entry point
├── app/
│   ├── __init__.py         # Flask app factory & global JSON error handlers
│   ├── config.py           # Configuration constants & validation limits
│   ├── db.py               # SQLite connection lifecycle & schema initialization
│   ├── models.py           # SymptomLog dataclass & JSON serialization
│   ├── validators.py       # Strict input validation & UTC ISO-8601 normalization
│   ├── repository.py       # Parameterized SQLite queries & uniqueness handling
│   ├── services.py         # Business logic, unique timestamps, 30-day trend math
│   ├── routes.py           # REST API endpoints & static UI serving
│   └── static/
│       ├── index.html      # Semantic HTML5 UI
│       ├── styles.css      # Responsive clinical stylesheet
│       └── app.js          # Form logic, error handling, table, CSV export & SVG chart
└── tests/
    ├── conftest.py         # Isolated temporary DB & Flask test client fixtures
    ├── test_validators.py  # Validation & timestamp normalization unit tests
    ├── test_repository.py  # SQLite persistence, sorting & constraint tests
    └── test_api.py         # End-to-end API & 30-day trend integration tests
```

---

## Setup & Run Steps

### Prerequisites
- Python 3.10+ (tested on Python 3.13.7)

### 1. Clone the Repository
```bash
git clone https://github.com/bommali-rajesh/patient-log.git
cd patient-log
```

### 2. Create a Virtual Environment & Install Dependencies
**Windows (PowerShell):**
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

**macOS / Linux:**
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 3. Run the Application
```bash
python run.py
```
Open your browser to `http://127.0.0.1:5000`.

*(Optional environment variables: `HEALTHTRACK_HOST`, `HEALTHTRACK_PORT`, `HEALTHTRACK_DEBUG`.)*

### 4. Run the Automated Test Suite
```bash
python -m pytest -v
```
All **44 tests** run against isolated temporary SQLite databases (your local `data/healthtrack.db` is untouched).

---

## API Reference

| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/` | Serves the HealthTrack web interface |
| `GET` | `/api/health` | Health check (`{"status": "ok"}`) |
| `POST` | `/api/symptoms` | Submit a new symptom log (`patient_id`, `symptom_description`, `severity`, optional `timestamp`) |
| `GET` | `/api/patients/<patient_id>/symptoms` | Retrieve all logs for `<patient_id>` sorted ascending by `timestamp` |
| `GET` | `/api/symptoms?patient_id=<id>` | Query-parameter alias returning sorted logs for `<id>` |
| `GET` | `/api/patients/<patient_id>/trends` | 30-day daily average severity series & provider summary insights |
| `GET` | `/api/patients` | List patients with recorded logs |
| `POST` | `/api/demo/seed` | Idempotently populate 10 sample entries over the last 30 days for `PAT-DEMO-01` |

### Example `POST /api/symptoms` Request & Responses
**Request (`201 Created`):**
```json
{
  "patient_id": "PAT-001",
  "symptom_description": "Persistent headache behind left eye",
  "severity": 7
}
```
**Success Response (`201 Created`):**
```json
{
  "message": "Symptom log recorded successfully.",
  "data": {
    "id": 1,
    "patient_id": "PAT-001",
    "symptom_description": "Persistent headache behind left eye",
    "severity": 7,
    "timestamp": "2026-12-06T09:00:00.000000Z",
    "created_at": "2026-12-06T09:00:00.000000Z"
  }
}
```
**Error Responses:**
- **`400 Bad Request`**: `{"error": "symptom_description cannot be empty.", "field": "symptom_description"}` (also triggered for severity outside `1`–`10`, boolean/non-integer severity, invalid `patient_id`, or malformed JSON).
- **`409 Conflict`**: `{"error": "A symptom log for patient '...' already exists at '...'.", "field": "timestamp"}` when an explicit `timestamp` duplicates an existing entry for the same patient.

---

## Key Technical Decisions & Trade-Offs

1. **Layered Architecture (`routes` → `validators` → `services` → `repository` / `db`)**:
   Separating HTTP transport, input normalization, business rules, and SQLite persistence keeps each module small and independently testable without spinning up a server.
2. **Fixed-Width UTC ISO-8601 Timestamps (`%Y-%m-%dT%H:%M:%S.%fZ`)**:
   In SQLite `TEXT` comparisons, variable-width timestamps like `2026-12-06T09:00:00Z` vs. `2026-12-06T09:00:00.500Z` sort incorrectly because ASCII `'Z'` (`90`) > `'.'` (`46`). Normalizing every timestamp to fixed-width UTC with 6 microsecond digits guarantees SQLite `ORDER BY timestamp ASC` matches exact chronological order.
3. **Per-Patient Unique Timestamp Enforcement**:
   The `symptom_logs` table enforces `UNIQUE(patient_id, timestamp)` and indexes `(patient_id, timestamp ASC)`. When `timestamp` is omitted, `_generate_unique_timestamp` checks for collisions and advances by 1 microsecond if back-to-back calls share the same clock tick, preventing collisions under rapid submissions. Explicit duplicate timestamps return `409 Conflict`.
4. **Technology Trade-Offs**:
   - **Flask + Vanilla JS vs. React/SPA**: Fewer frontend component abstractions in exchange for zero build pipeline, zero `node_modules` overhead, and single-command startup (`python run.py`).
   - **SQLite + Parameterized SQL vs. PostgreSQL + ORM**: Single-writer concurrency in exchange for zero external server setup, transparent queries, and real SQL `CHECK` / `UNIQUE` constraints isolated behind `app/repository.py`.
   - **Native SVG Chart vs. CDN Chart Library**: Slightly more coordinate math in `app/static/app.js` in exchange for zero external script dependencies and full offline reliability.
5. **Security, Validation & Scope**:
   - **Defense in Depth**: `validate_severity` explicitly rejects Python `bool` values (`isinstance(True, int)` is `True`), floats, and out-of-range integers before hitting SQLite's `CHECK (severity >= 1 AND severity <= 10)` constraint.
   - **Injection & XSS Safety**: All SQL queries use `?` parameter binding, and the frontend renders user-supplied text strictly via `textContent` (never `innerHTML`).
   - **Auth Scope**: Authentication/authorization is out of scope for this MVP; `patient_id` acts as a validated lookup identifier (`^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$`). Production deployment would layer patient/provider authentication and route-level access control.

---

## AI Usage

In accordance with the AI disclosure policy:
- **AI Tool Used**: Antigravity AI coding assistant (Gemini).
- **Parts Touched**: Assisted in scaffolding the Flask backend (`app/`), frontend HTML/CSS/JS (`app/static/`), `pytest` suite (`tests/`), and documentation (`README.md`).
- **What I Verified & Changed**:
  - Ran the full 44-test suite (`python -m pytest -v`) locally and verified all tests pass against isolated temporary SQLite databases.
  - Started the local server (`python run.py`) and manually verified symptom submission, ascending table ordering (latest at the bottom), validation/network error banners with Retry recovery, CSV export, and the 30-day SVG trend chart in the browser.
  - Verified edge-case protections including fixed-width UTC timestamp normalization for SQLite sorting, explicit boolean rejection in `validate_severity`, and monotonic microsecond collision avoidance for rapid requests.
  - Created the public GitHub repository (`https://github.com/bommali-rajesh/patient-log`) and updated this `README.md` with setup instructions, requirements mapping, and architectural trade-offs.
