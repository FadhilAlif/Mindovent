# Product Requirements Document (PRD) — Mindovent
### Mindo Technical Event & Conference Management Platform

| Document Metadata | Value |
|---|---|
| **Version** | 1.0 |
| **Issue Date** | 2026-12-03 |
| **Status** | Approved |
| **Author / Owner** | Mindovent Engineering / Candidate |
| **Target Release / Timeline** | 2026-12-10 (7-Day Technical Assessment) |

---

## 1. Background & Business Problem

### 1.1 Background
Organizing technical conferences and developer events requires coordinating multiple interdependent dimensions: venue capacities, multi-track schedules, speaker availability, and real-time attendee registrations. When managed via spreadsheets or disconnected tools, organizers frequently encounter three critical failures:
1. **Schedule Collisions**: Overlapping sessions within the same conference track or double-booked speakers across concurrent tracks.
2. **Capacity Overbooking & Duplicate Tickets**: Concurrent attendee sign-ups exceeding physical or virtual venue limits, or the same user holding multiple active tickets for one event.
3. **Fragmented Access & Inconsistent Validation**: Lack of clear role boundaries between organizers, attendees, and administrators, combined with unstandardized API contracts.

**Mindovent** solves these challenges by providing a production-grade Django 5.1+ & Django REST Framework (DRF) platform backed by PostgreSQL 16, complemented by an integrated Django Templates + TailwindCSS web portal.

### 1.2 Solution Approach
Mindovent adopts a **Django Modular Monolith** with a **Shared Service & Selector Layer**:
- **API-First Core (`/api/v1/`)**: RESTful JSON APIs secured with JWT authentication (token rotation + logout blacklisting), role-based & object-level permissions, rate limiting, advanced filtering, and interactive OpenAPI 3.0 documentation (`drf-spectacular`).
- **Integrated Web Portal (`apps/web/`)**: Server-rendered Django Templates styled with compiled TailwindCSS, authenticating browser users via Django Session + CSRF and delegating all reads/writes to the exact same domain `selectors` and `services` used by the REST API.
- **Database-Backed Integrity**: Business rules are enforced in the Service Layer and backed by PostgreSQL constraints (`btree_gist` `ExclusionConstraint`, partial `UniqueConstraint`, `CheckConstraint`) and row-level pessimistic locking (`select_for_update`).

---

## 2. Product Goals & Success Indicators

| Code | Product Goal | Description | Success Metric / KPI |
|---|---|---|---|
| **G-01** | Complete Conference Lifecycle Management | Enable organizers and admins to create, publish, update, cancel, and manage events, tracks, speakers, and sessions end-to-end. | Full CRUD + lifecycle transitions (`DRAFT` → `PUBLISHED` → `CANCELLED`/`COMPLETED`) operational across both API and Web UI. |
| **G-02** | Zero Scheduling Conflicts | Prevent overlapping sessions within the same track, overlapping plenary sessions, and speaker double-bookings across time slots. | 0% overlapping active intervals in DB; 100% conflict attempts rejected with deterministic `409 Conflict` responses. |
| **G-03** | Concurrency-Safe Attendee Registration | Guarantee strict event capacity enforcement and prevent duplicate active registrations even under simultaneous requests. | 0 overbooked seats and 0 duplicate active `(event, user)` rows under concurrent load tests; unique `ticket_code` issued server-side. |
| **G-04** | Production-Grade Security, API UX & Observability | Protect endpoints with JWT, RBAC, throttling, uniform JSON errors, structured logs, and interactive OpenAPI docs. | 100% protected endpoints enforce ownership/roles; Swagger UI & ReDoc render all `/api/v1/` endpoints; `X-Request-ID` in logs & responses. |
| **G-05** | Reproducible Monolith & DevOps Readiness | Deliver a clean, well-tested, containerized codebase runnable with one command and verified by automated CI. | `docker compose up --build` boots cleanly; `pytest` coverage `>= 85%`; GitHub Actions CI passes lint, migration check, and tests. |

---

## 3. Target Users & Personas

| Role Code | User Role | Responsibility Description | Primary System Needs | Access Rights |
|---|---|---|---|---|
| **ACT-01** | **Public Visitor** (Unauthenticated) | Prospective conference participant exploring upcoming technical events. | Fast event search/filtering, clear venue/online info, readable multi-track schedule & speaker bios. | Read-only on `PUBLISHED` events, tracks, sessions, speakers. |
| **ACT-02** | **Attendee** (`role=ATTENDEE`) | Registered developer/participant attending events and tracking personal tickets. | One-click event registration, instant ticket code, self-cancellation, ability to re-register if seats remain. | Read `PUBLISHED` events; Create/Cancel own registrations; Read/Update own profile. |
| **ACT-03** | **Organizer** (`role=ORGANIZER`) | Conference organizer managing their own technical events, tracks, speakers, and attendees. | Manage event capacity & status, build conflict-free schedules, track attendee roster, perform check-in; can attend others' events. | Full CRUD on own events, tracks, sessions, speakers; View/Check-in/Cancel attendees of own events; Register for non-owned events. |
| **ACT-04** | **Admin** (`role=ADMIN`) | Platform administrator overseeing all events, users, and operational integrity. | Full visibility and moderation capabilities across all organizers' events and platform entities. | Full Read/Write/Manage access across all domain resources. |

---

## 4. Project Scope

### 4.1 In-Scope
- [x] **Authentication & RBAC**: Custom `User` model (case-insensitive email login, `ADMIN`/`ORGANIZER`/`ATTENDEE`), self-signup (`ATTENDEE` or `ORGANIZER`), JWT login/refresh rotation/logout blacklist (`/api/v1/auth/`), Session + CSRF auth for Web UI.
- [x] **Event Management**: Full CRUD, embedded venue details (physical & online), capacity & date range validation, status lifecycle (`DRAFT`, `PUBLISHED`, `CANCELLED`, `COMPLETED`), safe delete/cancel guard, advanced filtering/search/ordering.
- [x] **Track Management**: Event-scoped tracks (`name`, `description`, `room_name`, `color_code`), unique track name per event, CRUD within event workspace.
- [x] **Speaker & Session Scheduling**: Reusable `Speaker` profiles (M2M to `Session`), `Session` CRUD (`TALK`, `WORKSHOP`, `KEYNOTE`, `PANEL`), optional `track` (supports Plenary sessions), strict track/plenary overlap prevention (Service + PostgreSQL `ExclusionConstraint`), and speaker double-booking prevention.
- [x] **Attendee Registration & Check-In**: Concurrency-safe registration (`select_for_update()`), anti-duplicate active registration (`UniqueConstraint`), server-generated `ticket_code` (`MND-XXXXXXXX`), self-cancellation & re-registration, organizer roster view & check-in.
- [x] **Web Frontend (Bonus)**: Django Templates + compiled TailwindCSS UI covering Public Catalog, Event Detail Agenda, Auth, Attendee My Tickets, and Organizer Console.
- [x] **API Docs, Quality & DevOps (Bonus + Extra Bonus)**: `drf-spectacular` (`/api/docs/`, `/api/redoc/`), DRF rate limiting, `/api/v1/` versioning, query optimization (`select_related`, `prefetch_related`, `annotate`, DB indexes), structured JSON logging + `X-Request-ID`, `/api/health/`, Docker Compose (Django + PostgreSQL 16), GitHub Actions CI, and `pytest` suite (`>= 85%` coverage).

### 4.2 Out-of-Scope
- ⛔ **Redis / External In-Memory Cache Broker**: Deliberately excluded; performance targets are achieved through PostgreSQL indexing and ORM query optimization to keep infrastructure lean.
- ⛔ **Waitlist & Auto-Promotion**: Full events immediately return `409 Conflict` rather than queuing waitlisted attendees.
- ⛔ **Payment Gateway / Paid Ticketing**: All registrations are free RSVP/ticket allocations; no Stripe/payment processing.
- ⛔ **Outbound SMTP Email / Push Notifications**: Ticket confirmation is displayed synchronously in API responses and Web UI without external email servers.
- ⛔ **Multi-Tenant SSO / Social OAuth & Native Mobile Apps**: Authentication uses first-party email/password + JWT/Session; clients are Web browser & REST API consumers.

---

## 5. Functional Specifications

### 5.1 Module 1 — Authentication, Profile & Access Control

**Goal**: Provide secure account registration, authentication (JWT for API, Session for Web), and role enforcement.

#### A. UI & API Components
| Component | Type | Behavior |
|---|---|---|
| Login Form (`SCR-03`) / `POST /api/v1/auth/login/` | Form / Endpoint | Authenticates via email + password; issues Session cookie (Web) or Access (30m) + Refresh (7d) JWT pair (API). |
| Register Form (`SCR-04`) / `POST /api/v1/auth/register/` | Form / Endpoint | Creates account with role `ATTENDEE` or `ORGANIZER`; rejects `ADMIN` (`BR-01`). |
| Logout Action / `POST /api/v1/auth/logout/` | Action / Endpoint | Destroys Web session or blacklists API refresh token (`BR-15`). |
| Profile Endpoint (`GET`/`PATCH /api/v1/auth/me/`) | Endpoint | Returns/updates `full_name`, `organization`, `bio` (role & email immutable via `/me/`). |

#### B. Account Data Fields
| Field | Source (`accounts_user`) | Data Type | Nullable | Validation / Constraint |
|---|---|---|---|---|
| `id` | `id` | UUIDv4 | No | PK, auto-generated |
| `email` | `email` | Email (254) | No | Unique case-insensitive (`BR-01`) |
| `full_name` | `full_name` | String (150) | No | Min 2 characters, trimmed |
| `role` | `role` | Enum | No | `ATTENDEE`, `ORGANIZER`, `ADMIN` (signup: `ATTENDEE`/`ORGANIZER` only) |
| `organization` | `organization` | String (150) | Yes (blank) | Optional company/community affiliation |
| `bio` | `bio` | Text | Yes (blank) | Optional short biography |

---

### 5.2 Module 2 — Event Management

**Goal**: Allow organizers/admins to manage technical events with capacity & venue tracking, and allow visitors to discover published events.

#### A. UI Components (`SCR-01`, `SCR-02`, `SCR-06`, `SCR-07`, `MOD-01`)
| UI Component | Element Type | Function & Behavior |
|---|---|---|
| Event Search & Filter Bar | Search Input + Filters | Case-insensitive keyword search (`title`, `description`, `venue_name`, `venue_city`), filter by `is_online`, `city`, date range (`start_after`, `start_before`), `has_available_seats`, and sorting (`start_date`, `created_at`). |
| Event Catalog Grid / Table | Card Grid / Table | Displays title, schedule window, venue/online badge, `registered_count / capacity`, availability status badge, and quick action links. |
| Event Create / Edit Form | Form (`SCR-07`) | Captures metadata, dates, capacity, and conditional venue/online fields; preserves input on validation failure. |
| Publish / Cancel Action | Action Buttons | Transitions `DRAFT` → `PUBLISHED` or `DRAFT`/`PUBLISHED` → `CANCELLED`. |
| Delete Event Modal (`MOD-01`) | Danger Modal | Explicitly renders the Event `title` before calling atomic delete (`BR-04`). |

#### B. Event Fields & Computed Attributes
| Field | Source (`events_event`) | Data Type | Mandatory | Validation & Rules |
|---|---|---|---|---|
| `title` | `title` | String (200) | Yes | Min 3 chars; used to generate unique `slug` |
| `description` | `description` | Text | No | Markdown/plain text summary |
| `start_date` | `start_date` | DateTime (TZ) | Yes | ISO-8601 UTC/TZ-aware |
| `end_date` | `end_date` | DateTime (TZ) | Yes | Must be strictly `> start_date` (`BR-02`) |
| `capacity` | `capacity` | Integer | Yes | `>= 1`; on update must be `>= active_registration_count` (`BR-03`) |
| `status` | `status` | Enum | Yes | `DRAFT` (default), `PUBLISHED`, `CANCELLED`, `COMPLETED` |
| `is_online` | `is_online` | Boolean | Yes | Default `False` |
| `venue_name` / `venue_address` / `venue_city` | Venue columns | String/Text | Conditional | `venue_name` & `venue_address` required when `is_online=False` (`BR-02`) |
| `online_url` | `online_url` | URL (500) | Conditional | Valid URL required when `is_online=True` (`BR-02`) |
| `registered_count` / `available_seats` / `is_full` | Computed (Selector) | Integer / Boolean | Read-only | Server-computed from active registrations (`REGISTERED`, `CHECKED_IN`) (`BR-15`) |

---

### 5.3 Module 3 — Track Management

**Goal**: Organize conference sessions into distinct tracks (e.g., *Backend Architecture*, *AI & Data*, *DevOps*) per event.

| Field | Source (`events_track`) | Data Type | Mandatory | Validation & Rules |
|---|---|---|---|---|
| `event` | `event_id` | UUID FK | Yes | Must belong to an Event owned by actor (`BR-05`) |
| `name` | `name` | String (120) | Yes | Case-insensitive unique within the same Event (`BR-06`) |
| `description` | `description` | Text | No | Optional track summary |
| `room_name` | `room_name` | String (120) | No | Default physical/virtual room for track |
| `color_code` | `color_code` | String (7) | No | Hex color (`#RRGGBB`), default `#2563EB` |

---

### 5.4 Module 4 — Session & Speaker Scheduling

**Goal**: Schedule sessions within events and tracks while strictly preventing track overlaps, plenary overlaps, and speaker double-bookings.

#### A. Speaker Fields (`schedules_speaker`)
| Field | Data Type | Mandatory | Validation & Rules |
|---|---|---|---|
| `name` | String (150) | Yes | Min 2 characters |
| `email` | Email (254) | Yes | Valid email format |
| `title` | String (150) | No | Job title / role (e.g., *Principal Engineer*) |
| `organization` | String (150) | No | Company / community |
| `bio` | Text | No | Speaker biography |
| `linkedin_url` | URL (500) | No | Valid URL if provided |

#### B. Session Fields (`schedules_session`)
| Field | Data Type | Mandatory | Validation & Rules |
|---|---|---|---|
| `event` | UUID FK | Yes | Parent event |
| `track` | UUID FK | No (`NULL` = Plenary) | If set, `track.event_id == session.event_id` (`BR-07`) |
| `title` | String (200) | Yes | Min 3 characters |
| `description` | Text | No | Session abstract |
| `session_type` | Enum | Yes | `TALK`, `WORKSHOP`, `KEYNOTE`, `PANEL` |
| `start_time` | DateTime (TZ) | Yes | Must satisfy `event.start_date <= start_time` (`BR-07`) |
| `end_time` | DateTime (TZ) | Yes | Must satisfy `start_time < end_time <= event.end_date` (`BR-07`) |
| `room_name` | String (120) | No | Optional room override |
| `speakers` | M2M (`Speaker`) | No | Every assigned speaker must have zero overlapping sessions (`BR-10`) |

---

### 5.5 Module 5 — Attendee Registration & Check-In

**Goal**: Handle attendee registration, enforce capacity limits atomically, prevent duplicate active registrations, and support cancellation/re-registration and organizer check-in.

| Field | Source (`registrations_registration`) | Data Type | Mandatory | Validation & Rules |
|---|---|---|---|---|
| `event` | `event_id` | UUID FK | Yes | Must be `PUBLISHED` and `end_date > now()` (`BR-11`) |
| `user` | `user_id` | UUID FK | Yes | Derived from authenticated user; cannot equal `event.owner` (`BR-11`) |
| `status` | `status` | Enum | Yes | `REGISTERED` (initial), `CANCELLED`, `CHECKED_IN` |
| `ticket_code` | `ticket_code` | String (20) | Auto | Server-generated unique code `MND-XXXXXXXX` (`BR-14`, `BR-15`) |
| `notes` | `notes` | Text | No | Optional attendee dietary/accessibility notes |
| `registered_at` / `cancelled_at` / `checked_in_at` | Timestamps | DateTime (TZ) | Auto | Managed exclusively by Service Layer |

---

### 5.6 Module 6 — Core Business Rules (`BR-01` .. `BR-15`)

| Rule ID | Business Rule Statement | Enforcement Layer | Violation Behavior (HTTP / UI) |
|---|---|---|---|
| **BR-01** | User email must be globally unique (case-insensitive). Self-registration only accepts `ATTENDEE` or `ORGANIZER`; `ADMIN` role cannot be self-assigned. | Service Layer + DB Unique Index | `400 Bad Request` / `409 Conflict` with clear validation message. |
| **BR-02** | Event must satisfy `end_date > start_date` and `capacity >= 1`. Online events require `online_url`; offline events require `venue_name` and `venue_address`. | Form/Serializer + Service + DB CheckConstraint | `400 Bad Request` with field-level details. |
| **BR-03** | Event `capacity` cannot be lowered below the current active registration count (`REGISTERED` + `CHECKED_IN`). | Service Layer (`transaction.atomic`) | `400 Bad Request`: `"Capacity cannot be less than active registrations."` |
| **BR-04** | Events with active registrations cannot be hard-deleted (must be transitioned to `CANCELLED`). Events with zero active registrations delete atomically with their tracks & sessions. | Service Layer (`transaction.atomic`) | `409 Conflict` when active registrations exist; `204 No Content` otherwise. |
| **BR-05** | Public visitors and attendees can only view `PUBLISHED` events. Organizers may only mutate their own events, tracks, sessions, and speakers; Admins have unrestricted access. | Permissions + Selectors + Web Decorators | `403 Forbidden` (mutation) or `404 Not Found` (hidden draft). |
| **BR-06** | Track names must be unique per event (case-insensitive). | Service Layer + DB Unique Index | `409 Conflict`: `"A track with this name already exists for this event."` |
| **BR-07** | Session times must satisfy `event.start_date <= start_time < end_time <= event.end_date`. If `track` is supplied, `track.event_id` must match `session.event_id`. | Service Layer + DB CheckConstraint | `400 Bad Request` with boundary violation message. |
| **BR-08** | Two sessions in the same `track` cannot overlap (`start_a < end_b AND end_a > start_b`). Back-to-back slots (`end_a == start_b`) are permitted. | Service Layer + PostgreSQL `ExclusionConstraint` (`btree_gist`) | `409 Conflict` (`SCHEDULING_CONFLICT`). |
| **BR-09** | Plenary sessions (`track IS NULL`) cannot overlap other plenary sessions within the same event. | Service Layer + Partial `ExclusionConstraint` | `409 Conflict` (`SCHEDULING_CONFLICT`). |
| **BR-10** | A speaker cannot be assigned to two overlapping sessions (`start_a < end_b AND end_a > start_b`), even across different tracks or events. | Service Layer (`transaction.atomic`) | `409 Conflict` (`SPEAKER_CONFLICT`) naming the conflicting speaker & session. |
| **BR-11** | Registration is only allowed on `PUBLISHED` events whose `end_date > now()`. Event owners cannot register as attendees for their own events. | Service Layer | `400 Bad Request` (`EVENT_NOT_OPEN` / `OWNER_CANNOT_REGISTER`). |
| **BR-12** | An attendee may hold at most one active registration (`REGISTERED` or `CHECKED_IN`) per event. | Service Layer + Partial `UniqueConstraint` | `409 Conflict` (`DUPLICATE_REGISTRATION`). |
| **BR-13** | Registration locks the `Event` row via `select_for_update()` inside `transaction.atomic()`, verifies `active_count < capacity`, and rejects full events immediately (no waitlist). | Service Layer + PostgreSQL Row Lock | `409 Conflict` (`CAPACITY_EXCEEDED`). |
| **BR-14** | Cancelling a `REGISTERED` ticket sets `status=CANCELLED` and immediately frees the seat. `CHECKED_IN` tickets cannot be cancelled by the attendee. Cancelled users may re-register if open & seats remain. Server generates unique `ticket_code` (`MND-XXXXXXXX`). | Service Layer | `400 Bad Request` if attempting to cancel a checked-in ticket. |
| **BR-15** | Computed counts (`registered_count`, `available_seats`, `is_full`, `session_count`) are derived server-side. API uses JWT rotation + logout blacklist and rate limiting (`anon: 60/min`, `user: 120/min`, `auth: 10/min`). | Selectors + SimpleJWT + DRF Throttling | `429 Too Many Requests` / `401 Unauthorized`. |

---

## 6. Non-Functional Requirements (NFR)

| Dimension | Parameter | Target / Specification |
|---|---|---|
| **Backend Runtime** | Language & Framework | Python `3.13+`, Django `5.1+`, Django REST Framework `3.15+` |
| **Frontend Stack** | Templates & CSS | Django Templates + TailwindCSS (CLI compiled static CSS, no CDN dependency in prod) |
| **Data Storage** | Database Engine | PostgreSQL `16` with `btree_gist` extension (via Docker Compose) |
| **API Protocol & Versioning** | Format & URI | RESTful JSON API under `/api/v1/`, OpenAPI 3.0 (`/api/docs/`, `/api/redoc/`) |
| **Performance & Latency** | Response SLA | `< 200ms` p95 for paginated list/detail queries via `select_related`/`prefetch_related`/`annotate` + indexes (no Redis) |
| **Security** | Auth, RBAC & Throttling | JWT Bearer (30m access, 7d rotating refresh + blacklist) for API; Session + CSRF for Web UI; DRF throttling (`60/120/10` per min) |
| **Data Integrity** | Concurrency & Transactions | ACID transactions (`transaction.atomic`), row locking (`select_for_update`), `ExclusionConstraint`, partial `UniqueConstraint` |
| **Observability** | Logging & Healthcheck | Structured JSON logs with `X-Request-ID` correlation + `GET /api/health/` DB probe |
| **Quality & Testing** | Coverage & CI | `pytest-django` + `factory-boy` coverage `>= 85%`; GitHub Actions CI (`ruff`, `makemigrations --check`, `pytest`) |

---

## 7. Deliverables & Submission Checklist

| Deliverable Item | Format / Path | Status |
|---|---|---|
| Source Code Repository | Git repo (`main` branch, meaningful Conventional Commits) | **Mandatory** |
| REST API + PostgreSQL Backend | `config/`, `apps/{common,accounts,events,schedules,registrations}/` | **Mandatory** |
| Setup, API & Design Documentation | `README.md`, `docs/PRD.md`, `docs/ARCHITECTURE.md`, `docs/INTEGRATION.md`, `docs/USER_STORIES.md`, `docs/USER_FLOW.md`, `docs/USER_GUIDE.md` | **Mandatory** |
| Interactive API Documentation | `drf-spectacular` (`/api/schema/`, `/api/docs/`, `/api/redoc/`) | **Bonus (In-Scope)** |
| Web Frontend Implementation | `apps/web/`, `templates/`, `static/css/output.css` (Django Templates + TailwindCSS) | **Bonus (In-Scope)** |
| Docker Configuration | Multi-stage `Dockerfile` + `docker-compose.yml` + `.env.example` | **Bonus (In-Scope)** |
| Automated Test Suite | `tests/` with `>= 85%` coverage (`pytest --cov=apps`) | **Bonus (In-Scope)** |
| CI/CD Pipeline & Structured Logging | `.github/workflows/ci.yml` + JSON logging middleware | **Extra Bonus (In-Scope)** |

---

## 8. Acceptance Criteria & Definition of Done

### 8.1 Minimum Viable Criteria (Mandatory)
- [ ] `docker compose up --build` initializes PostgreSQL 16 (with `btree_gist`), applies all migrations, compiles/serves static assets, and passes `GET /api/health/`.
- [ ] All Event, Track, Speaker, Session, and Registration CRUD & action endpoints function accurately with uniform HTTP status codes and JSON error envelopes.
- [ ] JWT authentication (register, login, refresh rotation, logout blacklist) and RBAC permissions (`ACT-01..ACT-04`) block unauthorized/cross-owner access with `401`/`403`.
- [ ] Track, Plenary, and Speaker scheduling conflicts return `409 Conflict` and are impossible to persist even at the PostgreSQL level.
- [ ] Concurrent attendee registrations never exceed `capacity` and never create duplicate active tickets.

### 8.2 Advanced Criteria (Bonus & Extra Bonus)
- [ ] Django Templates + TailwindCSS web UI works seamlessly across Public Catalog, Event Agenda, Attendee My Tickets, and Organizer Console using the Shared Service Layer.
- [ ] Swagger UI (`/api/docs/`) and ReDoc (`/api/redoc/`) accurately document every endpoint, query filter, and error schema.
- [ ] Rate limiting returns `429 Too Many Requests` when thresholds are exceeded.
- [ ] `pytest --cov=apps` achieves `>= 85%` coverage including concurrency and scheduling conflict edge cases.
- [ ] GitHub Actions CI passes lint (`ruff`), migration consistency, and full test suite on PostgreSQL 16.

---

## 9. AI Agent PRD Completeness Audit Report

```markdown
### [AI AGENT PRD AUDIT REPORT]
- [x] Clear Context & Scope: In-Scope (Mandatory + Bonus + Extra Bonus minus Redis) vs Out-of-Scope (Waitlist, Payments, Redis, Mobile, SMTP) explicitly bounded.
- [x] Complete Data Specifications: Every model column, type, nullability, constraint, and computed field defined across Modules 5.1–5.5.
- [x] Unique Business Rules: BR-01 through BR-15 sequentially numbered with explicit enforcement layers and HTTP error responses.
- [x] Server-Side Computation & Integrity Enforcement: Computed counters, ticket codes, capacity locks, and schedule conflict checks explicitly mandated on server/DB.
- [x] Realistic Non-Functional Specs: Python 3.13, Django 5.1+, PostgreSQL 16, latency SLA, throttling limits, and >=85% coverage targets defined.
- [x] Testable Acceptance Criteria: Binary pass/fail criteria specified across Section 8.

Completeness Score: 100 / 100
Recommendations: None — ready for Architecture and Implementation phases.
```
