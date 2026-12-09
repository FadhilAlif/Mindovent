# Mindovent — Technical Event & Conference Management Platform

**Mindovent** is a production-ready **Django 5.1+ & Django REST Framework** platform for managing technical conferences, multi-track session schedules, speaker lineups, and concurrency-safe attendee registrations, backed by **PostgreSQL 16** and a **Django Templates + TailwindCSS** web portal.

---

## Key Features

1. **Event Management**
   - Full CRUD & lifecycle transitions (`DRAFT` → `PUBLISHED` → `CANCELLED` / `COMPLETED`).
   - Conditional venue validation (physical `venue_name` & `venue_address`, or `online_url` for virtual events).
   - Server-computed capacity metrics (`registered_count`, `available_seats`, `is_full`, `session_count`).
   - Capacity reduction guard (`capacity >= active_registrations`) and safe deletion guard (blocks hard delete with `409 Conflict` when active attendees exist).
2. **Track Management**
   - Event-scoped tracks (`name`, `room_name`, hex `color_code`) with case-insensitive uniqueness per event.
3. **Conflict-Free Session & Speaker Scheduling**
   - Reusable `Speaker` profiles (M2M to `Session`).
   - Supports track-scoped sessions and trackless **Plenary / Keynote** sessions (`track = null`).
   - Enforces event time-window bounds and blocks **Track overlaps**, **Plenary overlaps**, and **Speaker double-bookings** (across tracks and events) in both the Service Layer and PostgreSQL via `btree_gist` **`ExclusionConstraint`** (`tstzrange(..., '[)')`, allowing back-to-back sessions).
4. **Concurrency-Safe Attendee Registration**
   - Locks the parent `Event` row using `select_for_update()` inside `transaction.atomic()` to eliminate race-condition overbooking.
   - Prevents duplicate active tickets via Service checks + PostgreSQL partial `UniqueConstraint` (`WHERE status IN ('REGISTERED', 'CHECKED_IN')`), while allowing re-registration after `CANCELLED`.
   - Issues unique server-generated ticket codes (`MND-XXXXXXXX`) and supports organizer door check-in (`CHECKED_IN`).
5. **Security, Observability & Bonus Deliverables**
   - Custom `User` model (`email` login + `ADMIN` / `ORGANIZER` / `ATTENDEE` RBAC + object-level ownership).
   - Dual Auth: **JWT** (30m access, 7d rotating refresh + logout blacklisting) for `/api/v1/` and **Session + CSRF** for the Web UI.
   - Interactive **OpenAPI 3.0** docs (`/api/docs/` Swagger UI, `/api/redoc/`, `/api/schema/`).
   - Rate limiting (`anon: 60/min`, `user: 120/min`, `auth: 10/min`), uniform JSON error envelopes, structured JSON logs with `X-Request-ID`, and `GET /api/health/`.
   - **Django Templates + TailwindCSS** portal styled with the Mindo brand palette (`#E67617` & `#3E8E97`).
   - **Docker Compose** one-command setup + **GitHub Actions CI** pipeline.

---

## Architecture Overview

Mindovent is built as a **Django Modular Monolith** with a **Shared Service & Selector Layer**:

- **`config/`**: Split settings (`base.py`, `local.py`, `production.py`, `test.py`) driven by environment variables (zero hardcoded production secrets).
- **`apps/common/`**: `BaseModel` (`UUIDv4` PK + timestamps), RBAC permissions, custom DRF exception handler, pagination, throttling, `RequestIDMiddleware` + JSON logging, `/api/health/`, `btree_gist` migration, and `seed_demo` command.
- **`apps/accounts/`**: Custom `User`, registration/auth services, JWT rotation & logout blacklist endpoints.
- **`apps/events/`**: `Event` & `Track` models, `django-filter` FilterSets, query-optimized selectors (`select_related`, `prefetch_related`, `annotate`), and atomic services.
- **`apps/schedules/`**: `Speaker` & `Session` models (named `schedules` to avoid colliding with `django.contrib.sessions`), PostgreSQL `ExclusionConstraint`, and conflict-prevention services.
- **`apps/registrations/`**: `Registration` model, partial `UniqueConstraint`, `select_for_update()` ticketing services, and check-in workflow.
- **`apps/web/`**: Thin server-rendered presentation layer consuming only domain `services` and `selectors` (zero direct ORM mutations).

For detailed diagrams and specifications, see the documentation suite:
- [Product Requirements Document](docs/PRD.md)
- [System Architecture & Database Schema (ERD + ADRs)](docs/ARCHITECTURE.md)
- [Integration Specification (API v1, Monolith, Docker & CI/CD)](docs/INTEGRATION.md)
- [User Stories & Acceptance Criteria](docs/USER_STORIES.md)
- [User Flow Diagrams](docs/USER_FLOW.md)
- [End-User Guide](docs/USER_GUIDE.md)

---

## Tech Stack & Third-Party Libraries

| Library | Purpose & Justification |
|---|---|
| `Django>=5.1,<5.2` | Core modular monolith framework, ORM, migrations, Session/CSRF auth, and templates |
| `djangorestframework>=3.15` | RESTful API serializers, generics, filtering, throttling, and uniform exception handling |
| `djangorestframework-simplejwt>=5.3` | Stateless JWT authentication with refresh token rotation and logout blacklisting |
| `drf-spectacular>=0.27` | OpenAPI 3.0 schema generation, Swagger UI, and ReDoc documentation |
| `django-filter>=24.3` | Declarative query parameter filtering (`city`, `is_online`, `start_after`, `has_available_seats`, `track`, `status`) |
| `psycopg[binary]>=3.2` | Modern PostgreSQL 16 driver supporting `btree_gist` exclusion constraints & row locks |
| `django-environ>=0.11` | Clean `.env` and environment variable parsing across local, Docker, test, and production |
| `whitenoise>=6.8` & `gunicorn>=23.0` | Production-ready WSGI serving and compressed static asset delivery without Nginx overhead |
| `tailwindcss` (`^3.4.17`) | Utility-first CSS compiled to `static/css/output.css` in multi-stage Docker build |
| `pytest`, `pytest-django`, `pytest-cov`, `factory-boy`, `ruff` | Fast PostgreSQL-backed automated test suite, deterministic factories, coverage gate, and linting |

---

## Quick Start

### Option 1: Docker Compose (Recommended)

1. **Create your local `.env` file**:
   ```bash
   cp .env.example .env
   ```
   *(Update `SECRET_KEY` and `POSTGRES_PASSWORD` for non-local deployments.)*

2. **Build and start Django + PostgreSQL 16**:
   ```bash
   docker compose up -d --build
   ```
   The multi-stage `Dockerfile` compiles TailwindCSS, installs Python dependencies, runs PostgreSQL migrations (including `btree_gist`), collects static files, and starts Gunicorn on port `8000`.

3. **Seed demo data (idempotent)**:
   ```bash
   docker compose exec web python manage.py seed_demo
   ```

4. **Open in browser**:
   - **Web Portal**: `http://localhost:8000/`
   - **Swagger UI**: `http://localhost:8000/api/docs/`
   - **ReDoc**: `http://localhost:8000/api/redoc/`
   - **Health Probe**: `http://localhost:8000/api/health/`

### Option 2: Local Development Setup

```bash
# 1. Start PostgreSQL 16 container
docker compose up -d db

# 2. Setup Python 3.13+ virtual environment
python -m venv .venv
source .venv/bin/activate        # Windows PowerShell: .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# 3. Compile TailwindCSS
npm install
npm run build:css

# 4. Configure environment, migrate, seed, and run
cp .env.example .env             # Ensure DATABASE_URL points to localhost:5432
python manage.py migrate
python manage.py seed_demo
python manage.py runserver
```

### Demo Accounts (from `seed_demo`)

| Role | Email | Password |
|---|---|---|
| **Admin** | `admin@mindovent.dev` | `AdminPass123!` |
| **Organizer** | `organizer@mindovent.dev` | `OrganizerPass123!` |
| **Attendee** | `attendee@mindovent.dev` | `AttendeePass123!` |

---

## API Reference & Examples

- **OpenAPI Schema**: `GET /api/schema/` (import directly into Postman or Insomnia)
- **Swagger UI**: `GET /api/docs/`
- **ReDoc**: `GET /api/redoc/`

| Group | Endpoints |
|---|---|
| **System** | `GET /api/health/` |
| **Auth** | `POST /api/v1/auth/register/`, `POST /api/v1/auth/login/`, `POST /api/v1/auth/refresh/`, `POST /api/v1/auth/logout/`, `GET/PATCH /api/v1/auth/me/` |
| **Events & Tracks** | `GET/POST /api/v1/events/`, `GET/PUT/PATCH/DELETE /api/v1/events/{id}/`, `POST /api/v1/events/{id}/publish/`, `POST /api/v1/events/{id}/cancel/`, `GET/POST /api/v1/events/{event_id}/tracks/`, `GET/PUT/PATCH/DELETE /api/v1/tracks/{id}/` |
| **Speakers & Sessions** | `GET/POST /api/v1/speakers/`, `GET/PUT/PATCH/DELETE /api/v1/speakers/{id}/`, `GET/POST /api/v1/events/{event_id}/sessions/`, `GET/PUT/PATCH/DELETE /api/v1/sessions/{id}/` |
| **Registrations** | `POST/GET /api/v1/events/{event_id}/registrations/`, `GET /api/v1/registrations/me/`, `POST /api/v1/registrations/{id}/cancel/`, `POST /api/v1/registrations/{id}/check-in/` |

### Sample API Flow (`curl`)

```bash
# 1. Login to obtain JWT access token
curl -s -X POST http://localhost:8000/api/v1/auth/login/ \
  -H "Content-Type: application/json" \
  -d '{"email": "attendee@mindovent.dev", "password": "AttendeePass123!"}'

# 2. Filter published events with open seats
curl -s "http://localhost:8000/api/v1/events/?city=Jakarta&has_available_seats=true"

# 3. Register for an event (concurrency-safe)
curl -s -X POST http://localhost:8000/api/v1/events/<EVENT_UUID>/registrations/ \
  -H "Authorization: Bearer <ACCESS_TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{"notes": "Front row preferred"}'
```

### Standard JSON Error Envelope
```json
{
  "success": false,
  "error": {
    "code": "SCHEDULING_CONFLICT",
    "message": "Session overlaps with an existing session on this track.",
    "details": {
      "track": ["Time slot overlaps with 'Opening Keynote' (...)"]
    }
  },
  "request_id": "9f8c2a1e-4b3a-4d7c-9e12-0a1b2c3d4e5f"
}
```

---

## Database Schema Summary

All domain models use `UUIDv4` primary keys. Full ERD and column/index definitions are documented in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

- **`accounts_user`**: Email-authenticated user with case-insensitive unique index and `role` check constraint.
- **`events_event`**: Event metadata, embedded venue/online fields, status lifecycle, `(status, start_date)` composite index, and date/capacity check constraints.
- **`events_track`**: Event tracks with case-insensitive unique `(event_id, LOWER(name))`.
- **`schedules_speaker`**: Reusable speaker directory with lowercased email index.
- **`schedules_session`** + **`schedules_session_speakers`**: Sessions with `btree_gist` PostgreSQL `ExclusionConstraint`s (`excl_session_track_overlap` and `excl_session_plenary_overlap`).
- **`registrations_registration`**: Tickets with unique `ticket_code` and partial `UniqueConstraint` (`uq_registration_active_event_user`) on active statuses.

---

## Testing, Coverage & CI/CD

All tests execute directly against **PostgreSQL 16** (including multi-threaded concurrency locking tests and raw DB `ExclusionConstraint` / `UniqueConstraint` checks).

```bash
# Run lint & format checks
ruff check .
ruff format --check .

# Validate migrations & OpenAPI schema
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py spectacular --validate --fail-on-warn --file /dev/null

# Run full pytest suite with coverage gate (>= 85%)
pytest --cov=apps --cov-report=term-missing --cov-fail-under=85 -v
```

GitHub Actions ([.github/workflows/ci.yml](.github/workflows/ci.yml)) automatically runs TailwindCSS compilation, Ruff lint/formatting, Django system/migration checks, OpenAPI validation, and the PostgreSQL 16 `pytest` coverage gate on every push and pull request.

---

## Assumptions & Design Decisions

1. **Django Modular Monolith + Shared Service Layer (No Redis)**: Both `/api/v1/` and `apps/web/` invoke the exact same `services` and `selectors`. Query performance is achieved via `select_related`, `prefetch_related`, database-level `COUNT` annotations, and indexes without adding a Redis broker container.
2. **App Naming (`apps/schedules`)**: Named `schedules` rather than `sessions` to prevent Django app-label conflicts with `django.contrib.sessions`.
3. **Back-to-Back Sessions & Plenary Support**: Half-open PostgreSQL `tstzrange(start_time, end_time, '[)')` ranges permit consecutive sessions (`10:00–11:00` + `11:00–12:00`) while strictly blocking overlaps. Nullable `track` enables conference-wide Plenary sessions without overlapping each other.
4. **No Waitlist**: Full events deterministically reject new registrations with `409 Conflict` (`CAPACITY_EXCEEDED`); cancelled tickets immediately reopen seats for re-registration.
5. **Safe Event Deletion**: Events with active registrations (`REGISTERED` or `CHECKED_IN`) cannot be hard-deleted (`409 Conflict`) and must be transitioned to `CANCELLED`; unattended events delete atomically with their tracks and sessions.
