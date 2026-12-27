# SchedResQ — Intelligent Timetable Recovery and Optimization System

**Tagline:** *Understand. Analyse. Repair. Verify.*  
**Event:** AIgnite 2026

SchedResQ is a database-backed, constraint-validated web application built for college timetable coordinators to analyse unexpected timetable disruptions, compute valid repairs using deterministic constraint search, independently verify that no clashes are introduced, simulate outcomes safely, and publish student notices only after coordinator approval.

---

## Core Workflow

1. **Natural-Language Disruption Input** — Coordinator describes a disruption (e.g., `"Patil sir is on leave after 11."`).
2. **Structured Interpretation & Clarification** — Google Gemini (optional) or the deterministic fallback parser extracts resource, category, date, and half-open time interval (`[11:00, 18:00)`). Ambiguous or missing-date inputs trigger targeted clarification.
3. **Data Readiness & Impact Analysis** — Checks completeness of qualifications, availability, room types, and capacities without ever inventing missing data; identifies directly affected vs. unaffected lectures.
4. **Deterministic Constraint Solver** — Searches jointly across all affected lectures using backtracking with forward pruning and lexicographic optimization (minimizing changed entries, preserving earlier repairs, minimizing teacher/room changes).
5. **Independent Validation Centre** — Separately validates the complete proposed timetable against all 9 hard constraints (`PASS`, `FAIL`, `NOT CONFIGURED`) and separates pre-existing baseline conflicts.
6. **What-If Simulation** — Previews before-and-after timetables in memory without modifying database records or publishing notices.
7. **Transactional Approval & Versioning** — Commits approved repairs in a database transaction, creates a new `TimetableVersion`, records `AuditLog`, blocks stale/duplicate proposals, and generates class-specific `StudentNotice` entries.
8. **Sequential Disruptions** — Subsequent disruptions automatically run against the latest approved timetable version.

---

## Technology Stack

- **Backend:** Python 3.12, Flask 3.1, Flask-SQLAlchemy, Flask-Migrate, Flask-WTF (CSRF), Gunicorn
- **Database:** SQLite (development), PostgreSQL via `psycopg` (production)
- **AI (Optional):** Official Google Gen AI Python SDK (`google-genai`) + Deterministic Fallback Parser
- **Optimization:** Deterministic backtracking constraint-search engine with documented node/time limits
- **Frontend:** HTML5, CSS3, JavaScript, Bootstrap 5, Bootstrap Icons
- **Testing:** `pytest` (22 automated tests covering NL parsing, readiness, impact, solver, validator, simulation, approval, sequential disruptions, CSV import/export, persistence, and E2E routes)

---

## Official AIgnite 2026 Sample Data

Seeded idempotently on first startup (never overwrites existing production data):

- **Timetable (v1):**
  - `10:00–11:00` | `SY-A` | `DSA` | `Patil` | `301`
  - `11:00–12:00` | `SY-A` | `DBMS Lab` | `Kulkarni` | `Lab 2`
  - `11:00–12:00` | `SY-B` | `DSA` | `Patil` | `302`
  - `12:00–13:00` | `SY-B` | `Maths` | `Joshi` | `302`
- **Teacher Availability:** `Joshi` (`10:00–12:00`), `Deshmukh` (`11:00–13:00`), `Kulkarni` (`12:00–13:00`)
- **Room Availability:** `303` (`10:00–13:00`), `Lab 1` (`12:00–13:00`)

Unconfigured qualifications (such as `Deshmukh` for `DSA`) and unconfigured capacities are intentionally left blank and surfaced in the UI rather than assumed.

---

## Local Windows Setup & Run

```powershell
# 1. Create and activate virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Install dependencies
pip install -r requirements.txt

# 3. Configure environment (optional: copy .env.example to .env)
copy .env.example .env

# 4. Run the application
python app.py
```

Open `http://127.0.0.1:5000` in your browser.  
Default coordinator credentials (configurable via `.env`): `coordinator` / `schedresq-admin`.

---

## Running Automated Tests

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

---

## Environment Variables

| Variable | Description | Default |
|---|---|---|
| `FLASK_ENV` | `development` or `production` | `development` |
| `SECRET_KEY` | Flask session & CSRF signing secret | dev fallback |
| `DATABASE_URL` | SQLite or PostgreSQL connection string | `sqlite:///schedresq.db` |
| `COORDINATOR_USERNAME` | Coordinator login username | `coordinator` |
| `COORDINATOR_PASSWORD` | Coordinator login password | `schedresq-admin` |
| `INSTITUTION_TIMEZONE` | IANA timezone for explicit `today`/`tomorrow` | `Asia/Kolkata` |
| `SOLVER_MAX_NODES` | Deterministic solver node limit | `5000` |
| `SOLVER_TIME_LIMIT_SECONDS` | Solver wall-clock limit (seconds) | `5.0` |
| `GEMINI_API_KEY` | Optional Google Gemini API key | empty (uses fallback) |
| `GEMINI_MODEL` | Gemini model ID | `gemini-2.5-flash` |

---

## Public Deployment (Render + PostgreSQL)

See [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) for step-by-step GitHub, Render Web Service, and PostgreSQL setup using `render.yaml` and `Procfile`.
