# Chronis — Mini Privacy-Aware Memory Timeline

A focused, working prototype for Chronis that stores timestamped daily memory events (`conversation`, `location`, `physiological`, `note`), displays them in a chronological timeline, enforces category-level privacy permissions in the backend, and records a read-only audit log of data and privacy actions.

---

## Table of Contents

- [Architecture & Design](#architecture--design)
- [Assumptions](#assumptions)
- [Setup & Running](#setup--running)
- [Running Tests](#running-tests)
- [API Documentation](#api-documentation)
- [Short Engineering Note](#short-engineering-note)

---

## Architecture & Design

```text
chronis-memory-timeline/
├── app/
│   ├── main.py              # FastAPI app, startup seeding, static frontend serving
│   ├── config.py            # Environment-backed configuration (pydantic-settings)
│   ├── database.py          # SQLAlchemy engine & per-request session dependency
│   ├── models.py            # ORM tables: users, events, permissions, audit_logs
│   ├── schemas.py           # Pydantic v2 validation & response schemas
│   ├── seed.py              # Idempotent demo user, 4 default ON permissions, 10 sample events
│   ├── services/
│   │   ├── audit.py         # Append-only audit log writer & paginated reader
│   │   ├── permissions.py   # Fail-closed permission lookup & toggle service
│   │   └── events.py        # Privacy-enforced event queries & CRUD
│   └── routers/
│       ├── events.py        # /events endpoints
│       ├── permissions.py   # /permissions endpoints
│       └── audit.py         # /audit-log read-only endpoint
├── frontend/
│   ├── index.html           # Simple timeline, privacy toggles, and audit view
│   ├── styles.css
│   └── app.js
└── tests/
    ├── conftest.py          # Isolated temporary SQLite test database & TestClient
    ├── test_events.py       # CRUD, filtering, pagination, validation, idempotent seeding
    ├── test_privacy.py      # Backend enforcement & dynamic permission toggles
    └── test_audit.py        # Audit trail creation & read-only enforcement
```

### Database Schema

Four separate tables are modeled in SQLAlchemy (`app/models.py`) and backed by SQLite by default (or PostgreSQL via `DATABASE_URL`):

1. `users`: `id`, `username`, `display_name`, `created_at`
2. `events`: `id`, `user_id` (FK -> `users.id`), `timestamp`, `type`, `title`, `content`, `created_at`
3. `permissions`: `id`, `user_id` (FK -> `users.id`), `event_type`, `enabled`, `updated_at` (unique `(user_id, event_type)`)
4. `audit_logs`: `id`, `timestamp`, `user_id` (FK -> `users.id`), `action`, `event_type`, `result`, `details`

---

## Assumptions

- **Single seeded demo user**: Per the assignment scope, full authentication/JWT is intentionally omitted. Startup seeds `demo_user` (`id=1`) with all 4 permissions initialized to `ON` (`enabled=True`) and 10 realistic sample events from a single day. All endpoints default to `DEFAULT_USER_ID=1` while accepting an optional `user_id` query/body parameter so multi-user data separation is already modeled in the schema.
- **Privacy semantics on writes vs. reads**: Privacy toggles control *access/disclosure* (`GET /events` and `GET /events/{id}`). Ingestion (`POST /events`) and user-initiated deletion (`DELETE /events/{id}`) remain allowed so events can still be recorded or removed while a category is hidden from reads.
- **Fail-closed default**: If a permission row is missing for any reason, `is_event_type_enabled` treats that category as disabled (`False`).

---

## Setup & Running

### 1. Prerequisites

- Python 3.11+ (tested on Python 3.13)

### 2. Install Dependencies

```bash
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS / Linux:
# source .venv/bin/activate

pip install -r requirements.txt
```

### 3. Configure Environment Variables

Copy `.env.example` to `.env` (optional—defaults work out of the box for local SQLite):

```bash
cp .env.example .env
```

Available environment variables:

| Variable | Default | Description |
| --- | --- | --- |
| `APP_NAME` | `Chronis Mini Privacy-Aware Memory Timeline` | OpenAPI title |
| `APP_ENV` | `development` | Environment label |
| `DATABASE_URL` | `sqlite:///./chronis.db` | SQLAlchemy DB URL (`sqlite:///...` or `postgresql://...`) |
| `DEFAULT_USER_ID` | `1` | Default seeded user ID |
| `SEED_DEMO_DATA` | `true` | Seed demo user, permissions, and 10 events on startup |
| `LOG_LEVEL` | `INFO` | Application log level |

### 4. Start the Application

```bash
uvicorn app.main:app --reload --port 8000
```

- **Simple Frontend UI**: http://127.0.0.1:8000/
- **Interactive Swagger / OpenAPI Docs**: http://127.0.0.1:8000/docs
- **OpenAPI JSON Spec**: http://127.0.0.1:8000/openapi.json

---

## Running Tests

Each test runs against an isolated temporary SQLite database (via `tmp_path` in `tests/conftest.py`) so your local `chronis.db` is never touched.

```bash
python -m pytest
```

---

## API Documentation

### Events

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/events` | List permitted events chronologically. Supports `type`, `limit` (1–100), `offset`, `order` (`asc`/`desc`), `user_id`. |
| `GET` | `/events/{id}` | Fetch a single event by ID. Returns `403` if its category is `OFF`, `404` if missing. |
| `POST` | `/events` | Create an event (`type`, `title`, `content`, optional `timestamp` and `user_id`). Returns `201`. |
| `DELETE` | `/events/{id}` | Delete an event by ID and log `DELETE_EVENT`. |

### Privacy Permissions

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/permissions` | List all four category permissions (`conversation`, `location`, `physiological`, `note`). |
| `PATCH` | `/permissions/{event_type}` | Set `{"enabled": true \| false}` for a category and write a `PERMISSION_UPDATED` audit log. |

### Audit Log (Read-Only)

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/audit-log` | Read-only paginated audit trail (`limit`, `offset`, `user_id`), ordered newest-first. Write methods return `405`. |

### Quick `curl` Verification

```bash
# 1. List permitted timeline events
curl "http://127.0.0.1:8000/events?limit=5&offset=0"

# 2. Turn OFF the "location" category
curl -X PATCH "http://127.0.0.1:8000/permissions/location" \
  -H "Content-Type: application/json" \
  -d '{"enabled": false}'

# 3. Verify backend blocks direct filtered requests (returns HTTP 403)
curl -i "http://127.0.0.1:8000/events?type=location"

# 4. Inspect the read-only audit log
curl "http://127.0.0.1:8000/audit-log?limit=10"
```

---

## Short Engineering Note

### 1. Where is authorization enforced and why?
Authorization is enforced in the **backend service layer** (`app/services/events.py` and `app/services/permissions.py`) *before* any event rows are counted for pagination or serialized back to the caller. Even if someone bypasses the frontend entirely and queries `/events`, `/events?type=location`, or `/events/{id}` directly via `curl` or Swagger, the database query itself filters out disabled categories (or rejects explicit requests for disabled categories). Enforcing it in the service layer—rather than in the frontend or only at a single router—guarantees every caller obeys the same privacy rules and prevents leaking sensitive payloads or even row counts of disabled categories.

### 2. What happens when a user requests data they are not allowed to see?
It depends on how the request is made, and both paths are fail-closed and audited:
- **Explicit request for a disabled category** (`GET /events?type=location` or `GET /events/{id}` where that event's type is `OFF`): the backend immediately blocks access with **HTTP `403 Forbidden`** and an explanatory error message, returns zero event fields, and records a `DENIED` entry (`READ_EVENTS` or `READ_EVENT`) in `audit_logs`.
- **Unfiltered timeline request** (`GET /events` without `type`): the SQL query restricts `Event.type IN (enabled_types)` before computing `total`, `limit`, and `offset`, so disabled categories are excluded at the database level (and if all four categories are `OFF`, it returns `items: []`, `total: 0` and logs `DENIED`).

### 3. What is one weakness that still exists in your implementation?
Because authentication is intentionally out of scope for this 2-day prototype, **caller identity is not cryptographically verified**: endpoints accept a `user_id` parameter (defaulting to `demo_user` #1) without a signed session/JWT token. In a real multi-user system, any caller could pass another `user_id` unless `user_id` is derived strictly from verified auth middleware. Additionally, SQLite writes audit logs synchronously inside the request transaction, which could become a write bottleneck under heavy concurrent traffic.

### 4. How would you change the system if it grew to 1 million events per user?
- **Database & Indexing**: Migrate from SQLite to PostgreSQL and partition the `events` table by `(user_id)` or time range (`timestamp` monthly/weekly partitions), keeping composite indexes on `(user_id, timestamp, id)` and `(user_id, type, timestamp)`.
- **Keyset (Cursor) Pagination**: Replace `OFFSET`/`LIMIT` pagination with cursor-based pagination (`WHERE (timestamp, id) > (:last_ts, :last_id)`), because large `OFFSET` scans degrade to $O(N)$ at 1M rows.
- **Count & Audit Scaling**: Avoid running an exact `COUNT(*)` on every timeline request (use keyset `limit + 1` for `has_more` or cached/approximate counts), and buffer/stream audit logs asynchronously (e.g., via a queue or batched append-only store) so read latency stays flat.

### 5. What would you improve with one additional day?
1. **Authentication & Ownership Middleware**: Add real JWT/session auth so `user_id` is extracted from verified credentials rather than a request parameter.
2. **Date-Range Filtering & Keyset Pagination**: Add `start_time`/`end_time` filters and cursor pagination on `GET /events` and `GET /audit-log`.
3. **Database Migrations & PostgreSQL CI**: Add Alembic migrations and a Docker Compose setup running PostgreSQL + automated pytest checks in CI.
