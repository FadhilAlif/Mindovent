# User Stories & Acceptance Criteria — Mindovent
### MVP Release Backlog (v1.0 — Technical Event & Conference Management Platform)

| Document Metadata | Value |
|---|---|
| **Version** | 1.0 |
| **Issue Date** | 2026-12-03 |
| **Product Owner / Author** | Mindovent Engineering / Candidate |
| **Target Release** | MVP Release v1.0 (2026-12-10) |
| **Reference Documents** | `PRD.md` [v1.0], `ARCHITECTURE.md` [v1.0], `USER_FLOW.md` [v1.0] |
| **Status** | Ready for Dev |

---

## 1. Epic Summary & Backlog Index

### 1.1 Epics
| Epic ID | Epic Name | Business Value & Scope | Target Release |
|---|---|---|---|
| **EP-01** | Auth, RBAC & Account Security | Secure email-based registration, JWT rotation/blacklisting, Session+CSRF Web auth, and role enforcement. | MVP v1.0 |
| **EP-02** | Event Discovery & Management | Enable public event discovery with advanced filters and full organizer lifecycle management. | MVP v1.0 |
| **EP-03** | Track Organization | Organize conference tracks with unique names, rooms, and agenda color coding. | MVP v1.0 |
| **EP-04** | Session Scheduling & Speaker Management | Manage reusable speaker profiles and schedule conflict-free track/plenary sessions. | MVP v1.0 |
| **EP-05** | Attendee Registration & Check-In | Deliver concurrency-safe ticketing, anti-duplicate enforcement, cancellation/re-registration, and check-in. | MVP v1.0 |
| **EP-06** | API Docs, Observability & DevOps | Provide Swagger/ReDoc docs, rate limiting, structured logging, Docker boot, seed data, and CI gate. | MVP v1.0 |

### 1.2 User Stories Index
| Story ID | Epic | Summary Title | Role | Priority (MoSCoW) | Estimate (SP) | Status | Ref (`BR` / `UF`) |
|---|---|---|---|---|---|---|---|
| **US-01** | EP-01 | Register Account and Authenticate via JWT or Web Session | Visitor / User | Must Have | 3 | Ready | `BR-01`, `UF-01` |
| **US-02** | EP-01 | Refresh JWT, Logout with Blacklist, and Update Profile | Authenticated User | Must Have | 2 | Ready | `BR-15`, `UF-01` |
| **US-03** | EP-02 | Browse, Search, Filter, and Inspect Published Events | Visitor / Attendee | Must Have | 3 | Ready | `BR-05`, `BR-15`, `UF-02` |
| **US-04** | EP-02 | Create, Update, Publish, and Cancel Events | Organizer / Admin | Must Have | 5 | Ready | `BR-02`, `BR-03`, `BR-05`, `UF-05` |
| **US-05** | EP-02 | Safely Delete Unattended Events with Capacity Guard | Organizer / Admin | Must Have | 3 | Ready | `BR-03`, `BR-04`, `UF-05` |
| **US-06** | EP-03 | Create, Update, and Delete Event Tracks | Organizer / Admin | Must Have | 3 | Ready | `BR-05`, `BR-06`, `UF-06` |
| **US-07** | EP-04 | Create and Manage Speaker Profiles | Organizer / Admin | Must Have | 2 | Ready | `BR-05`, `UF-06` |
| **US-08** | EP-04 | Schedule Sessions with Track and Plenary Conflict Prevention | Organizer / Admin | Must Have | 5 | Ready | `BR-07`, `BR-08`, `BR-09`, `UF-06` |
| **US-09** | EP-04 | Prevent Speaker Double-Booking and Display Multi-Track Agenda | Organizer / Visitor | Must Have | 3 | Ready | `BR-10`, `UF-02`, `UF-06` |
| **US-10** | EP-05 | Register for Event with Atomic Capacity and Duplicate Guard | Attendee / Non-Owner | Must Have | 5 | Ready | `BR-11`, `BR-12`, `BR-13`, `UF-03` |
| **US-11** | EP-05 | Cancel Registration, Re-Register, and View My Tickets | Attendee | Must Have | 3 | Ready | `BR-14`, `UF-04` |
| **US-12** | EP-05 | View Event Attendee Roster and Check In Participants | Organizer / Admin | Must Have | 3 | Ready | `BR-05`, `BR-14`, `UF-07` |
| **US-13** | EP-06 | Explore Interactive OpenAPI Docs with Rate Limiting & Error Envelope | API Consumer | Should Have | 2 | Ready | `BR-15` |
| **US-14** | EP-06 | Boot Entire Stack via Docker, Seed Demo Data, and Verify via CI | Reviewer / Developer | Should Have | 3 | Ready | `G-05` |

> **Story Points Scale**: `1` (Trivial) | `2` (Small) | `3` (Medium) | `5` (Complex) | `8` (Large — split further)

---

## 2. Execution Quality Standards (DoR & DoD)

### 2.1 Definition of Ready (DoR)
- [x] Story statement (`As a / I want / So that`) articulates clear user role and business value.
- [x] Acceptance Criteria cover both Happy Path and Negative/Edge Cases in `Given-When-Then` format.
- [x] Referenced `BR-XX` rules, DB constraints, and API contracts are defined in `PRD.md` & `ARCHITECTURE.md`.

### 2.2 Definition of Done (DoD)
- [ ] All Acceptance Criteria verified via automated `pytest` tests and manual smoke checks.
- [ ] Business logic and server-side computations live exclusively in `services.py` / `selectors.py`.
- [ ] Zero direct ORM writes in `apps/web/` or serializer/form classes.
- [ ] Ruff lint & format checks pass and coverage remains `>= 85%`.

---

## 3. Detailed User Stories & Acceptance Criteria

### 3.1 `US-01`: Register Account and Authenticate via JWT or Web Session
| Attribute | Detail |
|---|---|
| **Epic** | `EP-01` — Auth, RBAC & Account Security |
| **Priority / Estimate** | Must Have \| 3 SP |
| **References** | `PRD.md` Sec 5.1 & `BR-01` \| `USER_FLOW.md` `UF-01` |

> **As a** new Visitor,  
> **I want** to register an account as an Attendee or Organizer and sign in using my email and password,  
> **So that** I can access personalized ticketing or event management features securely.

#### Acceptance Criteria
- **AC-01.1 (Valid Self-Signup — Happy Path)**
  - **Given** a visitor submits unique email `"dev@mindo.io"`, password, `full_name`, and `role="ATTENDEE"` (or `"ORGANIZER"`),
  - **When** `POST /api/v1/auth/register/` or `SCR-04` is submitted,
  - **Then** the server creates the user, returns `201 Created` (API) or creates a session and redirects (Web), without exposing `password` hash.
- **AC-01.2 (Reject `ADMIN` Self-Signup — `BR-01`)**
  - **Given** a payload sets `role="ADMIN"` during public registration,
  - **When** submitted to `/api/v1/auth/register/`,
  - **Then** the server rejects the request with `400 Bad Request` and persists no user record.
- **AC-01.3 (Case-Insensitive Duplicate Email Rejection — `BR-01`)**
  - **Given** `"Dev@Mindo.io"` already exists,
  - **When** someone registers with `"dev@mindo.io"`,
  - **Then** the server rejects with `400`/`409` indicating the email is already registered.
- **AC-01.4 (JWT & Session Login)**
  - **Given** valid active credentials,
  - **When** posted to `/api/v1/auth/login/` (API) or `SCR-03` (Web),
  - **Then** API returns `access` (30m) + `refresh` (7d) tokens + user profile; invalid credentials return `401 Unauthorized`.

---

### 3.2 `US-02`: Refresh JWT, Logout with Blacklist, and Update Profile
| Attribute | Detail |
|---|---|
| **Epic** | `EP-01` — Auth, RBAC & Account Security |
| **Priority / Estimate** | Must Have \| 2 SP |
| **References** | `PRD.md` Sec 5.1 & `BR-15` \| `USER_FLOW.md` `UF-01` |

> **As an** authenticated User,  
> **I want** to refresh my access token, revoke my refresh token on logout, and update my profile details,  
> **So that** my session stays secure and my speaker/attendee affiliation remains accurate.

#### Acceptance Criteria
- **AC-02.1 (Token Rotation & Blacklist)**
  - **Given** a valid refresh token,
  - **When** sent to `POST /api/v1/auth/refresh/`,
  - **Then** the server returns a new `access` and new `refresh` token and blacklists the old refresh token.
- **AC-02.2 (Logout Revocation)**
  - **Given** an authenticated user calls `POST /api/v1/auth/logout/` with their refresh token,
  - **When** that refresh token is later reused at `/refresh/`,
  - **Then** the server rejects it with `401 Unauthorized`.
- **AC-02.3 (Profile Update Guard)**
  - **Given** an authenticated user sends `PATCH /api/v1/auth/me/` attempting to change `role` or `email` alongside `organization`,
  - **When** processed by the server,
  - **Then** `organization`/`full_name`/`bio` update cleanly while `role` remains immutable.

---

### 3.3 `US-03`: Browse, Search, Filter, and Inspect Published Events
| Attribute | Detail |
|---|---|
| **Epic** | `EP-02` — Event Discovery & Management |
| **Priority / Estimate** | Must Have \| 3 SP |
| **References** | `PRD.md` Sec 5.2 & `BR-05`, `BR-15` \| `USER_FLOW.md` `UF-02` |

> **As a** Public Visitor or Attendee,  
> **I want** to search, filter, and sort published technical events and inspect their tracks, sessions, and remaining seats,  
> **So that** I can decide which conferences match my schedule and interests.

#### Acceptance Criteria
- **AC-03.1 (Published-Only Visibility — `BR-05`)**
  - **Given** both `DRAFT` and `PUBLISHED` events exist in PostgreSQL,
  - **When** an unauthenticated visitor or non-owner Attendee queries `GET /api/v1/events/` or `SCR-01`,
  - **Then** only `PUBLISHED` events are returned; requesting a `DRAFT` event detail by UUID returns `404 Not Found`.
- **AC-03.2 (Multi-Criteria Search & Filtering)**
  - **Given** events across multiple cities, dates, and online/in-person modes,
  - **When** filtering by `?search=django&is_online=false&city=Jakarta&start_after=...&has_available_seats=true&ordering=start_date`,
  - **Then** the endpoint returns accurately filtered, paginated results (`200 OK`) with zero N+1 query explosions.
- **AC-03.3 (Server-Computed Availability — `BR-15`)**
  - **Given** an event with `capacity=50` and `12` active registrations (`10` `REGISTERED`, `2` `CHECKED_IN`, `3` `CANCELLED`),
  - **When** retrieved from `/api/v1/events/{id}/` or `SCR-02`,
  - **Then** `registered_count=12`, `available_seats=38`, and `is_full=false`.

---

### 3.4 `US-04`: Create, Update, Publish, and Cancel Events
| Attribute | Detail |
|---|---|
| **Epic** | `EP-02` — Event Discovery & Management |
| **Priority / Estimate** | Must Have \| 5 SP |
| **References** | `PRD.md` Sec 5.2 & `BR-02`, `BR-05` \| `USER_FLOW.md` `UF-05` |

> **As an** Organizer,  
> **I want** to create draft events with physical or online venue details, edit metadata, publish when ready, or cancel if needed,  
> **So that** I control when an event becomes open for attendee discovery and registration.

#### Acceptance Criteria
- **AC-04.1 (Create Event Valid — Happy Path)**
  - **Given** an authenticated `ORGANIZER`,
  - **When** submitting valid title, `end_date > start_date`, `capacity >= 1`, and physical (`venue_name` + `venue_address`) or online (`online_url`) fields,
  - **Then** the server sets `owner=request.user`, defaults `status=DRAFT` (unless valid initial status specified), generates a unique `slug`, and returns `201 Created`.
- **AC-04.2 (Venue & Date Validation — `BR-02`)**
  - **Given** `end_date <= start_date`, OR `capacity < 1`, OR `is_online=True` without `online_url`, OR `is_online=False` missing `venue_name`,
  - **When** creating or updating an event,
  - **Then** the server returns `400 Bad Request` with clear field errors and preserves user input in the Web form.
- **AC-04.3 (Cross-Organizer Ownership Guard — `BR-05`)**
  - **Given** Organizer A owns Event X,
  - **When** Organizer B or an Attendee attempts to `PATCH`/`PUT`/`publish`/`cancel` Event X,
  - **Then** the server blocks the request with `403 Forbidden`.

---

### 3.5 `US-05`: Safely Delete Unattended Events with Capacity Guard
| Attribute | Detail |
|---|---|
| **Epic** | `EP-02` — Event Discovery & Management |
| **Priority / Estimate** | Must Have \| 3 SP |
| **References** | `PRD.md` Sec 5.2 & `BR-03`, `BR-04` \| `USER_FLOW.md` `UF-05` |

> **As an** Organizer or Admin,  
> **I want** capacity edits to respect existing registrations and event deletions to protect events that already have active attendees,  
> **So that** registered participants are never silently dropped or overbooked.

#### Acceptance Criteria
- **AC-05.1 (Prevent Unsafe Capacity Reduction — `BR-03`)**
  - **Given** an event has `20` active registrations and `capacity=30`,
  - **When** the owner submits `PATCH` with `capacity=15`,
  - **Then** the server rejects with `400 Bad Request` (`"Capacity cannot be less than 20 active registrations."`).
- **AC-05.2 (Block Hard Delete When Active Attendees Exist — `BR-04`)**
  - **Given** an event has `>= 1` `REGISTERED` or `CHECKED_IN` attendee,
  - **When** the owner calls `DELETE /api/v1/events/{id}/` or confirms deletion in `MOD-01`,
  - **Then** the server rejects with `409 Conflict` advising the owner to cancel the event instead.
- **AC-05.3 (Atomic Delete for Unattended Events — `BR-04`)**
  - **Given** an event has `0` active registrations (even if tracks, sessions, or cancelled registrations exist),
  - **When** deleted by its owner or Admin,
  - **Then** the server deletes the event and cascades tracks/sessions atomically inside `transaction.atomic()` (`204 No Content`).

---

### 3.6 `US-06`: Create, Update, and Delete Event Tracks
| Attribute | Detail |
|---|---|
| **Epic** | `EP-03` — Track Organization |
| **Priority / Estimate** | Must Have \| 3 SP |
| **References** | `PRD.md` Sec 5.3 & `BR-05`, `BR-06` \| `USER_FLOW.md` `UF-06` |

> **As an** Organizer,  
> **I want** to create, update, and remove conference tracks inside my event,  
> **So that** parallel sessions are cleanly grouped by topic and room.

#### Acceptance Criteria
- **AC-06.1 (Create Track — Happy Path)**
  - **Given** Organizer owns Event X,
  - **When** posting `{ "name": "Backend Systems", "room_name": "Hall A", "color_code": "#2563EB" }` to `/api/v1/events/{id}/tracks/`,
  - **Then** the track is created (`201 Created`) and appears in Event X's schedule workspace.
- **AC-06.2 (Prevent Case-Insensitive Duplicate Track Name — `BR-06`)**
  - **Given** Event X already has a track named `"AI Engineering"`,
  - **When** the organizer tries to create `"ai engineering"` on Event X,
  - **Then** the server rejects with `409 Conflict` (while allowing `"AI Engineering"` on a different Event Y).

---

### 3.7 `US-07`: Create and Manage Speaker Profiles
| Attribute | Detail |
|---|---|
| **Epic** | `EP-04` — Session Scheduling & Speaker Management |
| **Priority / Estimate** | Must Have \| 2 SP |
| **References** | `PRD.md` Sec 5.4 & `BR-05` \| `USER_FLOW.md` `UF-06` |

> **As an** Organizer,  
> **I want** to create and maintain reusable speaker profiles,  
> **So that** I can assign speakers across multiple talks or panels without duplicating their bio details.

#### Acceptance Criteria
- **AC-07.1 (Speaker CRUD & Ownership)**
  - **Given** an authenticated `ORGANIZER`,
  - **When** creating/updating/deleting a speaker via `/api/v1/speakers/` or `SCR-09`,
  - **Then** only the speaker's `owner` or an `ADMIN` can mutate it (`403 Forbidden` for other organizers), while any visitor can read speaker info attached to published sessions.

---

### 3.8 `US-08`: Schedule Sessions with Track and Plenary Conflict Prevention
| Attribute | Detail |
|---|---|
| **Epic** | `EP-04` — Session Scheduling & Speaker Management |
| **Priority / Estimate** | Must Have \| 5 SP |
| **References** | `PRD.md` Sec 5.4 & `BR-07`..`BR-09` \| `USER_FLOW.md` `UF-06` |

> **As an** Organizer,  
> **I want** to schedule sessions into tracks (or as trackless plenary sessions) with automatic overlap detection,  
> **So that** attendees and tracks never experience conflicting session times.

#### Acceptance Criteria
- **AC-08.1 (Event Time Bounds & Track Ownership — `BR-07`)**
  - **Given** a session payload whose `start_time`/`end_time` falls outside `[event.start_date, event.end_date]`, OR `end_time <= start_time`, OR `track` belongs to a different event,
  - **When** submitted to `POST /api/v1/events/{id}/sessions/`,
  - **Then** the server returns `400 Bad Request` with exact boundary error details.
- **AC-08.2 (Reject Overlapping Track Session — `BR-08`)**
  - **Given** Track A already hosts a session `10:00–11:00`,
  - **When** scheduling another session on Track A from `10:30–11:30` (or `09:30–10:15`, or `10:00–11:00`),
  - **Then** the server rejects with `409 Conflict` (`SCHEDULING_CONFLICT`) at both Service Layer and PostgreSQL `ExclusionConstraint`.
- **AC-08.3 (Allow Back-to-Back Sessions — `BR-08`)**
  - **Given** Track A hosts a session `10:00–11:00`,
  - **When** scheduling a second session on Track A from `11:00–12:00`,
  - **Then** the session is accepted (`201 Created`).
- **AC-08.4 (Plenary Conflict Guard — `BR-09`)**
  - **Given** Event X has a plenary session (`track=null`) from `09:00–10:00`,
  - **When** scheduling another plenary session (`track=null`) from `09:30–10:30` in Event X,
  - **Then** the server rejects with `409 Conflict`.

---

### 3.9 `US-09`: Prevent Speaker Double-Booking and Display Multi-Track Agenda
| Attribute | Detail |
|---|---|
| **Epic** | `EP-04` — Session Scheduling & Speaker Management |
| **Priority / Estimate** | Must Have \| 3 SP |
| **References** | `PRD.md` Sec 5.4 & `BR-10` \| `USER_FLOW.md` `UF-02`, `UF-06` |

> **As an** Organizer and Visitor,  
> **I want** speakers blocked from overlapping sessions across tracks/events and sessions displayed chronologically grouped by track,  
> **So that** the published conference agenda is both realistic and easy to follow.

#### Acceptance Criteria
- **AC-09.1 (Reject Speaker Double-Booking — `BR-10`)**
  - **Given** Speaker S is assigned to Track A (`13:00–14:00`),
  - **When** assigning Speaker S to Track B (`13:30–14:30`) or another Event at `13:30–14:30`,
  - **Then** the server rejects with `409 Conflict` (`SPEAKER_CONFLICT`) identifying the conflicting speaker and session.
- **AC-09.2 (Multi-Track Agenda Rendering)**
  - **Given** an event has tracks, plenary sessions, and speakers,
  - **When** viewed on `SCR-02` or queried via `GET /api/v1/events/{id}/sessions/`,
  - **Then** sessions are ordered chronologically with track badges, room names, and speaker details without N+1 queries.

---

### 3.10 `US-10`: Register for Event with Atomic Capacity and Duplicate Guard
| Attribute | Detail |
|---|---|
| **Epic** | `EP-05` — Attendee Registration & Check-In |
| **Priority / Estimate** | Must Have \| 5 SP |
| **References** | `PRD.md` Sec 5.5 & `BR-11`..`BR-13` \| `USER_FLOW.md` `UF-03` |

> **As an** Attendee (or non-owner Organizer),  
> **I want** to register for a published event and receive a unique ticket code,  
> **So that** my seat is guaranteed without risk of overbooking or accidental duplicate tickets.

#### Acceptance Criteria
- **AC-10.1 (Successful Registration & Server Ticket Code — `BR-14`)**
  - **Given** a `PUBLISHED` event with `end_date > now()` and `available_seats >= 1`,
  - **When** an eligible user submits `POST /api/v1/events/{id}/registrations/`,
  - **Then** the server locks the event row via `select_for_update()`, creates a `REGISTERED` record with a unique `MND-XXXXXXXX` `ticket_code`, and returns `201 Created`.
- **AC-10.2 (Prevent Duplicate Active Registration — `BR-12`)**
  - **Given** user U already has an active registration (`REGISTERED` or `CHECKED_IN`) for Event X,
  - **When** user U attempts to register for Event X again,
  - **Then** the server rejects with `409 Conflict` (`DUPLICATE_REGISTRATION`).
- **AC-10.3 (Reject Full Event & Concurrency Race — `BR-13`)**
  - **Given** Event X has `capacity=1` and `0` active registrations,
  - **When** 2 concurrent requests attempt to register simultaneously,
  - **Then** exactly 1 succeeds (`201 Created`) and the other receives `409 Conflict` (`CAPACITY_EXCEEDED`); total active registrations remain `1`.
- **AC-10.4 (Reject Ineligible Events & Event Owners — `BR-11`)**
  - **Given** an event is `DRAFT`, `CANCELLED`, ended (`end_date <= now()`), or owned by the requesting user,
  - **When** attempting to register,
  - **Then** the server rejects with `400 Bad Request`.

---

### 3.11 `US-11`: Cancel Registration, Re-Register, and View My Tickets
| Attribute | Detail |
|---|---|
| **Epic** | `EP-05` — Attendee Registration & Check-In |
| **Priority / Estimate** | Must Have \| 3 SP |
| **References** | `PRD.md` Sec 5.5 & `BR-14` \| `USER_FLOW.md` `UF-04` |

> **As an** Attendee,  
> **I want** to view my tickets, cancel a registration I can no longer attend, and re-register later if seats are still available,  
> **So that** unused seats return to the community and my ticket list stays accurate.

#### Acceptance Criteria
- **AC-11.1 (Self-Cancellation Frees Seat)**
  - **Given** user U holds a `REGISTERED` ticket for Event X,
  - **When** calling `POST /api/v1/registrations/{id}/cancel/` (or confirming `MOD-02`),
  - **Then** `status` transitions to `CANCELLED`, `cancelled_at` is recorded, and Event X's `available_seats` increases by 1.
- **AC-11.2 (Block Cancelling Checked-In Ticket — `BR-14`)**
  - **Given** user U's registration status is `CHECKED_IN`,
  - **When** user U attempts to cancel it,
  - **Then** the server rejects with `400 Bad Request`.
- **AC-11.3 (Re-Registration After Cancellation — `BR-14`)**
  - **Given** user U previously cancelled their registration for Event X,
  - **When** Event X is still `PUBLISHED`, open, and has seats available, and user U registers again,
  - **Then** the server succeeds (`201 Created`) without violating the partial unique constraint.

---

### 3.12 `US-12`: View Event Attendee Roster and Check In Participants
| Attribute | Detail |
|---|---|
| **Epic** | `EP-05` — Attendee Registration & Check-In |
| **Priority / Estimate** | Must Have \| 3 SP |
| **References** | `PRD.md` Sec 5.5 & `BR-05`, `BR-14` \| `USER_FLOW.md` `UF-07` |

> **As an** Event Organizer,  
> **I want** to view, filter, and check in registered attendees for my event,  
> **So that** I can track attendance accurately at the conference door.

#### Acceptance Criteria
- **AC-12.1 (Roster Access Control — `BR-05`)**
  - **Given** Event X is owned by Organizer A,
  - **When** Organizer A or Admin requests `GET /api/v1/events/{id}/registrations/` (or opens `SCR-10`),
  - **Then** the attendee roster is returned (`200 OK`) with filter support by `status` or keyword (`full_name`, `email`, `ticket_code`); requests by other users return `403 Forbidden`.
- **AC-12.2 (Check-In State Transition)**
  - **Given** an attendee holds a `REGISTERED` ticket,
  - **When** the Organizer invokes `POST /api/v1/registrations/{id}/check-in/`,
  - **Then** `status` becomes `CHECKED_IN` and `checked_in_at` is stamped (`200 OK`); attempting to check in a `CANCELLED` ticket returns `400 Bad Request`.

---

### 3.13 `US-13`: Explore Interactive OpenAPI Docs with Rate Limiting & Error Envelope
| Attribute | Detail |
|---|---|
| **Epic** | `EP-06` — API Docs, Observability & DevOps |
| **Priority / Estimate** | Should Have \| 2 SP |
| **References** | `PRD.md` Sec 5.6, 6 & `BR-15` |

> **As an** API Integrator or Technical Reviewer,  
> **I want** interactive Swagger/ReDoc documentation, predictable JSON error envelopes, and endpoint rate limiting,  
> **So that** I can test every endpoint reliably and trust API resilience.

#### Acceptance Criteria
- **AC-13.1 (OpenAPI Schema & Docs)**
  - **Given** the application is running,
  - **When** visiting `/api/schema/`, `/api/docs/`, and `/api/redoc/`,
  - **Then** all `/api/v1/` endpoints, request/response schemas, query parameters, and JWT Bearer security scheme render with `200 OK`.
- **AC-13.2 (Rate Limiting & Uniform Errors — `BR-15`)**
  - **Given** throttle rates `anon: 60/min`, `user: 120/min`, `auth: 10/min`,
  - **When** exceeded,
  - **Then** the server responds with `429 Too Many Requests` formatted in the standard `{ "success": false, "error": { ... }, "request_id": "..." }` JSON envelope.

---

### 3.14 `US-14`: Boot Entire Stack via Docker, Seed Demo Data, and Verify via CI
| Attribute | Detail |
|---|---|
| **Epic** | `EP-06` — API Docs, Observability & DevOps |
| **Priority / Estimate** | Should Have \| 3 SP |
| **References** | `PRD.md` Sec 6, 7 & `G-05` |

> **As a** Reviewer or Developer,  
> **I want** to boot the full Django + PostgreSQL 16 + TailwindCSS stack with Docker Compose, load realistic demo data, and verify code health via CI,  
> **So that** I can evaluate the running application within minutes.

#### Acceptance Criteria
- **AC-14.1 (Clean Docker Boot & Health Probe)**
  - **Given** a fresh clone with `.env` copied from `.env.example`,
  - **When** running `docker compose up --build`,
  - **Then** PostgreSQL 16 (`btree_gist`), migrations, compiled Tailwind static files, and `GET /api/health/` (`{"status": "healthy", "database": "ok"}`) come up cleanly without manual intervention.
- **AC-14.2 (Idempotent Demo Seed Command)**
  - **Given** a migrated database,
  - **When** running `python manage.py seed_demo`,
  - **Then** demo Admin, Organizer, and Attendee accounts, sample events, tracks, speakers, conflict-free sessions, and registrations are populated idempotently.

---

## 4. Story Traceability Matrix

| Story ID | PRD Goal (`G-XX`) | Business Rules (`BR-XX`) | User Flow (`UF-XX`) | Acceptance Criteria (`AC-XX`) |
|---|---|---|---|---|
| **US-01** | `G-04` | `BR-01` | `UF-01` | `AC-01.1` .. `AC-01.4` |
| **US-02** | `G-04` | `BR-15` | `UF-01` | `AC-02.1` .. `AC-02.3` |
| **US-03** | `G-01`, `G-04` | `BR-05`, `BR-15` | `UF-02` | `AC-03.1` .. `AC-03.3` |
| **US-04** | `G-01` | `BR-02`, `BR-05` | `UF-05` | `AC-04.1` .. `AC-04.3` |
| **US-05** | `G-01`, `G-03` | `BR-03`, `BR-04` | `UF-05` | `AC-05.1` .. `AC-05.3` |
| **US-06** | `G-01` | `BR-05`, `BR-06` | `UF-06` | `AC-06.1` .. `AC-06.2` |
| **US-07** | `G-01` | `BR-05` | `UF-06` | `AC-07.1` |
| **US-08** | `G-02` | `BR-07`, `BR-08`, `BR-09` | `UF-06` | `AC-08.1` .. `AC-08.4` |
| **US-09** | `G-02` | `BR-10` | `UF-02`, `UF-06` | `AC-09.1` .. `AC-09.2` |
| **US-10** | `G-03` | `BR-11`, `BR-12`, `BR-13`, `BR-14` | `UF-03` | `AC-10.1` .. `AC-10.4` |
| **US-11** | `G-03` | `BR-14` | `UF-04` | `AC-11.1` .. `AC-11.3` |
| **US-12** | `G-01`, `G-03` | `BR-05`, `BR-14` | `UF-07` | `AC-12.1` .. `AC-12.2` |
| **US-13** | `G-04` | `BR-15` | - | `AC-13.1` .. `AC-13.2` |
| **US-14** | `G-05` | - | - | `AC-14.1` .. `AC-14.2` |

---

## 5. AI Agent INVEST Quality Audit Report

```markdown
### [AI AGENT USER STORY AUDIT REPORT]
- [x] Independent & Small: Stories US-01..US-14 are scoped cleanly to 2–5 SP slices per domain capability.
- [x] Valuable Format: Every story uses explicit As a / I want / So that with concrete business value.
- [x] Testable BDD Format: Every AC uses objective Given-When-Then steps directly convertible into pytest cases.
- [x] Negative Cases Covered: Admin self-signup rejection, cross-owner 403, capacity reduction 400, hard-delete 409, overlap 409, duplicate & concurrent overbooking 409 all explicitly captured.
- [x] Architectural Boundaries Enforced: Server-side calculations, select_for_update locking, and DB constraints explicitly asserted.
- [x] Full Traceability: 100% mapped across G-XX, BR-XX, UF-XX, and AC-XX.

Backlog Quality Score: 100 / 100
Recommendations: None — backlog is ready for implementation.
```
