# Integration Specification — Mindovent
### REST API v1 Contract, Django Monolith Boundaries, Infrastructure & CI/CD

| Document Metadata | Value |
|---|---|
| **Version** | 1.0 |
| **Issue Date** | 2026-12-03 |
| **API Version** | `/api/v1/` (OpenAPI 3.0 via `drf-spectacular`) |
| **Author / Owner** | Mindovent Engineering / Candidate |
| **Reference Documents** | `PRD.md` [v1.0], `ARCHITECTURE.md` [v1.0] |

---

## 1. REST API v1 Integration Contract

### 1.1 Base URLs, Versioning & Content Negotiation
- **Local Base URL**: `http://localhost:8000`
- **API Prefix**: `/api/v1/` (URLPathVersioning via DRF; unversioned utility endpoints live at `/api/health/`, `/api/schema/`, `/api/docs/`, `/api/redoc/`).
- **Content-Type**: `application/json` for all request and response bodies.
- **Timestamps**: ISO-8601 UTC (`YYYY-MM-DDTHH:MM:SSZ`) or explicit timezone offset (`+07:00`).

### 1.2 JWT Authentication Lifecycle
Authentication uses `djangorestframework-simplejwt` with rotating refresh tokens and logout blacklisting (`BR-15`):
- **Access Token Lifetime**: `30 minutes` (`Authorization: Bearer <access_token>`)
- **Refresh Token Lifetime**: `7 days` (`ROTATE_REFRESH_TOKENS=True`, `BLACKLIST_AFTER_ROTATION=True`)
- **Self-Signup Policy (`BR-01`)**: `POST /api/v1/auth/register/` accepts `role` in `{"ATTENDEE", "ORGANIZER"}` (defaults to `"ATTENDEE"`). Requests passing `"ADMIN"` are rejected with `400 Bad Request`.

#### Auth Sequence Example
```http
POST /api/v1/auth/login/
Content-Type: application/json

{
  "email": "attendee@mindovent.dev",
  "password": "AttendeePass123!"
}
```
Response (`200 OK`):
```json
{
  "access": "eyJhbGciOiJIUzI1NiIs...",
  "refresh": "eyJhbGciOiJIUzI1NiIs...",
  "user": {
    "id": "b1f2c3d4-0000-4000-8000-000000000001",
    "email": "attendee@mindovent.dev",
    "full_name": "Alex Attendee",
    "role": "ATTENDEE",
    "organization": "Mindo Community"
  }
}
```

### 1.3 Pagination, Filtering, Search & Ordering
All collection `GET` endpoints return DRF standard pagination (`page_size=20`, configurable via `?page_size=` up to `100`):
```json
{
  "count": 42,
  "next": "http://localhost:8000/api/v1/events/?page=2",
  "previous": null,
  "results": [ ... ]
}
```

| Resource | Supported Query Filters (`django-filter` + `SearchFilter` + `OrderingFilter`) |
|---|---|
| **`/api/v1/events/`** | `?search=` (`title`, `description`, `venue_name`, `venue_city`), `?status=`, `?is_online=`, `?city=`, `?start_after=`, `?start_before=`, `?has_available_seats=true`, `?ordering=start_date,-created_at` |
| **`/api/v1/events/{id}/tracks/`** | `?search=` (`name`, `room_name`) |
| **`/api/v1/events/{id}/sessions/`** | `?track=`, `?plenary=true`, `?session_type=`, `?speaker=`, `?search=` (`title`, `description`), `?ordering=start_time` |
| **`/api/v1/speakers/`** | `?search=` (`name`, `organization`, `title`), `?ordering=name` |
| **`/api/v1/events/{id}/registrations/`** | `?status=` (`REGISTERED`, `CHECKED_IN`, `CANCELLED`), `?search=` (`user__full_name`, `user__email`, `ticket_code`), `?ordering=-registered_at` |
| **`/api/v1/registrations/me/`** | `?status=`, `?ordering=-registered_at` |

### 1.4 Rate Limiting (DRF Throttling)
| Scope | Limit | Applies To | Exceeded Response |
|---|---|---|---|
| `anon` | `60/min` | Unauthenticated requests | `429 Too Many Requests` + `Retry-After` header |
| `user` | `120/min` | Authenticated API requests | `429 Too Many Requests` + `Retry-After` header |
| `auth` | `10/min` | `/api/v1/auth/register/`, `/login/`, `/refresh/` | `429 Too Many Requests` + `Retry-After` header |

### 1.5 Standard Error Envelope & Error Codes
All `4xx` / `5xx` API responses pass through `apps.common.exceptions.custom_exception_handler`:
```json
{
  "success": false,
  "error": {
    "code": "CAPACITY_EXCEEDED",
    "message": "Event capacity is full.",
    "details": {
      "event": ["All 100 seats are currently occupied."]
    }
  },
  "request_id": "3c7b2e10-91a4-4f29-a5d2-6e8b4f1d2a9c"
}
```

| Error Code | HTTP Status | Trigger Condition (`BR-XX`) |
|---|---|---|
| `VALIDATION_ERROR` | `400` | Invalid schema, date bounds (`BR-02`, `BR-07`), capacity reduction below active count (`BR-03`), owner self-registration (`BR-11`) |
| `AUTHENTICATION_FAILED` | `401` | Missing/expired/blacklisted JWT or invalid login credentials |
| `PERMISSION_DENIED` | `403` | Non-owner Organizer or Attendee attempting protected mutation (`BR-05`) |
| `NOT_FOUND` | `404` | Resource missing or unpublished `DRAFT` event accessed by non-owner (`BR-05`) |
| `SCHEDULING_CONFLICT` | `409` | Track or Plenary session time overlap (`BR-08`, `BR-09`) |
| `SPEAKER_CONFLICT` | `409` | Speaker double-booked across overlapping sessions (`BR-10`) |
| `DUPLICATE_REGISTRATION` | `409` | User already holds an active registration on event (`BR-12`) |
| `CAPACITY_EXCEEDED` | `409` | Active registration count reached `event.capacity` (`BR-13`) |
| `EVENT_HAS_ACTIVE_REGISTRATIONS` | `409` | Hard delete attempted on event with active attendees (`BR-04`) |
| `RATE_LIMIT_EXCEEDED` | `429` | Throttle limit breached (`BR-15`) |

### 1.6 Full Endpoint Reference & Sample Payloads

| Method | Endpoint | Auth | Notes |
|---|---|---|---|
| `GET` | `/api/health/` | Public | Returns `200 {"status": "healthy", "database": "ok"}` or `503` |
| `POST` | `/api/v1/auth/register/` | Public | Create `ATTENDEE` or `ORGANIZER` |
| `POST` | `/api/v1/auth/login/` | Public | Obtain JWT pair |
| `POST` | `/api/v1/auth/refresh/` | Public | Rotate refresh token |
| `POST` | `/api/v1/auth/logout/` | Bearer | Blacklist refresh token |
| `GET`/`PATCH` | `/api/v1/auth/me/` | Bearer | Read/update current user profile |
| `GET`/`POST` | `/api/v1/events/` | Public GET / `ORGANIZER\|ADMIN` POST | List published (plus owner's drafts) / create event |
| `GET`/`PUT`/`PATCH`/`DELETE` | `/api/v1/events/{id}/` | Public GET / Owner or `ADMIN` | Event detail, update (`BR-03`), atomic delete (`BR-04`) |
| `POST` | `/api/v1/events/{id}/publish/` | Owner or `ADMIN` | Transition `DRAFT` → `PUBLISHED` |
| `POST` | `/api/v1/events/{id}/cancel/` | Owner or `ADMIN` | Transition to `CANCELLED` |
| `GET`/`POST` | `/api/v1/events/{event_id}/tracks/` | Public GET / Owner or `ADMIN` | List/create tracks (`BR-06`) |
| `GET`/`PUT`/`PATCH`/`DELETE` | `/api/v1/tracks/{id}/` | Public GET / Owner or `ADMIN` | Manage individual track |
| `GET`/`POST` | `/api/v1/events/{event_id}/sessions/` | Public GET / Owner or `ADMIN` | List/schedule sessions (`BR-07..10`) |
| `GET`/`PUT`/`PATCH`/`DELETE` | `/api/v1/sessions/{id}/` | Public GET / Owner or `ADMIN` | Manage individual session |
| `GET`/`POST` | `/api/v1/speakers/` | Public GET / `ORGANIZER\|ADMIN` | List/create speaker profiles |
| `GET`/`PUT`/`PATCH`/`DELETE` | `/api/v1/speakers/{id}/` | Public GET / Owner or `ADMIN` | Manage speaker profile |
| `POST` | `/api/v1/events/{event_id}/registrations/` | Bearer (non-owner) | Concurrency-safe registration (`BR-11..14`) |
| `GET` | `/api/v1/events/{event_id}/registrations/` | Owner or `ADMIN` | Event attendee roster |
| `GET` | `/api/v1/registrations/me/` | Bearer | Current user's tickets |
| `POST` | `/api/v1/registrations/{id}/cancel/` | Ticket Owner / Event Owner / `ADMIN` | Cancel `REGISTERED` ticket |
| `POST` | `/api/v1/registrations/{id}/check-in/` | Event Owner or `ADMIN` | Mark `REGISTERED` → `CHECKED_IN` |

#### Sample Session Scheduling Payload (`POST /api/v1/events/{event_id}/sessions/`)
```json
{
  "track": "8f2a9c11-4432-4a91-9b22-1234567890ab",
  "title": "Zero-Downtime Migrations in Django & PostgreSQL",
  "description": "Practical patterns for concurrent index creation and schema evolution.",
  "session_type": "TALK",
  "start_time": "2026-12-15T10:00:00Z",
  "end_time": "2026-12-15T11:00:00Z",
  "room_name": "Hall A",
  "speaker_ids": ["7e1b5d22-1122-4c33-8d44-abcdef123456"]
}
```

---

## 2. Internal Django Monolith Integration

### 2.1 Shared Service & Selector Contract (`apps/web/` ↔ Domain Apps)
- **Strict Rule**: Views in `apps/web/views.py` and `apps/web/forms.py` **must never** call `Model.objects.create()`, `.update()`, `.delete()`, or `.save()` directly.
- Every browser POST action validates input via a Django `Form` (protected by `CsrfViewMiddleware`), invokes the corresponding function in `apps.<domain>.services`, catches domain exceptions (`ValidationError`, `ConflictError`, `PermissionDenied`), and surfaces user-friendly messages via `django.contrib.messages` while preserving submitted form state.
- Every browser GET action queries data exclusively via `apps.<domain>.selectors` so Web UI and REST API share identical `select_related`, `prefetch_related`, and `annotate` query optimizations.

### 2.2 Dual Authentication Boundary
| Surface | Mechanism | Storage / Header | Protection |
|---|---|---|---|
| **Web UI (`apps/web/`)** | Django Session (`SessionMiddleware`) | `HttpOnly` `sessionid` cookie | `CsrfViewMiddleware` + `@login_required` + `@role_required` |
| **REST API (`/api/v1/`)** | SimpleJWT Bearer | `Authorization: Bearer <token>` | Stateless JWT verification + RBAC permission classes + Throttling |

### 2.3 TailwindCSS Build Integration
- Source file: `static/src/input.css`
- Build scripts in `package.json`:
  - `npm run build:css`: `npx tailwindcss -i ./static/src/input.css -o ./static/css/output.css --minify`
  - `npm run watch:css`: Watch mode for local frontend iteration
- In Docker (`Dockerfile`), Stage 1 (`node:22-alpine`) compiles `static/css/output.css`; Stage 2 (`python:3.13-slim`) copies the compiled asset and runs `python manage.py collectstatic --noinput` served via **WhiteNoise**.

---

## 3. Infrastructure & Environment Integration

### 3.1 Docker Compose Topology (`docker-compose.yml`)
| Service | Image / Build | Port | Healthcheck & Startup Order |
|---|---|---|---|
| **`db`** | `postgres:16-alpine` | `5432` | `pg_isready -U $POSTGRES_USER -d $POSTGRES_DB` |
| **`web`** | Multi-stage `Dockerfile` | `8000` | `depends_on: db (condition: service_healthy)`; runs `migrate`, `collectstatic`, then `gunicorn config.wsgi:application` |

### 3.2 Environment Variables Contract (`.env.example`)
```ini
DJANGO_SETTINGS_MODULE=config.settings.local
SECRET_KEY=replace-with-secure-random-key
DEBUG=True
ALLOWED_HOSTS=localhost,127.0.0.1

POSTGRES_DB=mindovent
POSTGRES_USER=mindovent
POSTGRES_PASSWORD=mindovent
DATABASE_URL=postgres://mindovent:mindovent@db:5432/mindovent

JWT_ACCESS_TOKEN_MINUTES=30
JWT_REFRESH_TOKEN_DAYS=7

THROTTLE_ANON_RATE=60/min
THROTTLE_USER_RATE=120/min
THROTTLE_AUTH_RATE=10/min

LOG_LEVEL=INFO
```

### 3.3 Demo Data Seeding
Running `python manage.py seed_demo` (idempotent) provisions:
- 3 role accounts (`admin@mindovent.dev`, `organizer@mindovent.dev`, `attendee@mindovent.dev`)
- 3 realistic technical events (published multi-track conference, online workshop, draft event)
- Tracks, speakers, conflict-free sessions (including plenary keynote + parallel tracks), and sample registrations.

---

## 4. Observability, Documentation & CI/CD Integration

### 4.1 Structured JSON Logging & Correlation ID
`apps.common.middleware.RequestIDMiddleware` reads incoming `X-Request-ID` (or generates a `UUIDv4`), binds it to thread-local/contextvars logging, echoes `X-Request-ID` in every HTTP response header, and emits structured JSON logs:
```json
{
  "timestamp": "2026-12-03T14:35:00.123Z",
  "level": "INFO",
  "logger": "mindovent.request",
  "request_id": "3c7b2e10-91a4-4f29-a5d2-6e8b4f1d2a9c",
  "method": "POST",
  "path": "/api/v1/events/1234/registrations/",
  "status_code": 201,
  "duration_ms": 18.4,
  "user_id": "b1f2c3d4-0000-4000-8000-000000000001"
}
```

### 4.2 Healthcheck Probe (`GET /api/health/`)
- Executes `SELECT 1` against PostgreSQL.
- Returns `200 OK` (`{"status": "healthy", "database": "ok"}`) when DB responds, or `503 Service Unavailable` (`{"status": "unhealthy", "database": "error"}`) if unreachable.

### 4.3 OpenAPI 3.0 & API Client Import
- `GET /api/schema/` downloads the live `openapi.yaml` / JSON schema generated by `drf-spectacular`.
- Import `http://localhost:8000/api/schema/` directly into **Postman** or **Insomnia**, or interact directly in browser at `/api/docs/` (Swagger UI) and `/api/redoc/`.

### 4.4 GitHub Actions CI Pipeline (`.github/workflows/ci.yml`)
Triggered on `push` and `pull_request` to `main`:
1. Spin up `postgres:16-alpine` service container.
2. Install Python `3.13` and `requirements.txt`.
3. Run `ruff check .` and `ruff format --check .` (lint & style gate).
4. Run `python manage.py makemigrations --check --dry-run` (schema drift gate).
5. Run `pytest --cov=apps --cov-report=term-missing --cov-fail-under=85` (full unit, API, concurrency, and web view suite).
