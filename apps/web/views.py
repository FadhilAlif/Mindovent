"""Presentation views for Mindovent Web Portal.

All mutations delegate strictly to domain `services` and all reads to `selectors`.
"""

from django.contrib import messages
from django.contrib.auth import login as auth_login
from django.contrib.auth import logout as auth_logout
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import Http404
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST
from rest_framework.exceptions import AuthenticationFailed

from apps.accounts import services as account_services
from apps.accounts.models import UserRole
from apps.common.exceptions import (
    ConflictError,
    DomainError,
    NotFoundError,
    PermissionDeniedError,
)
from apps.events import selectors as event_selectors
from apps.events import services as event_services
from apps.events.filters import EventFilter
from apps.events.models import EventStatus
from apps.registrations import selectors as reg_selectors
from apps.registrations import services as reg_services
from apps.registrations.models import ACTIVE_REGISTRATION_STATUSES
from apps.schedules import selectors as schedule_selectors
from apps.schedules import services as schedule_services
from apps.web.decorators import organizer_or_admin_required
from apps.web.forms import (
    DATETIME_LOCAL_FORMAT,
    EventForm,
    LoginForm,
    RegisterForm,
    RegistrationNoteForm,
    SessionForm,
    SpeakerForm,
    TrackForm,
    normalize_aware_datetime,
)


def _attach_domain_errors_to_form(form, exc: DomainError) -> None:
    if isinstance(exc.details, dict) and exc.details:
        for field_name, errs in exc.details.items():
            target = field_name if field_name in form.fields else None
            err_list = errs if isinstance(errs, list) else [str(errs)]
            for msg in err_list:
                form.add_error(target, str(msg))
    else:
        form.add_error(None, exc.message)


def _pagination_query_string(request) -> str:
    params = request.GET.copy()
    params.pop("page", None)
    return params.urlencode()


# ---------------------------------------------------------------------------
# Auth Views (SCR-03, SCR-04)
# ---------------------------------------------------------------------------


def login_view(request):
    """Authenticate browser users via Django Session + CSRF (SCR-03)."""
    if request.user.is_authenticated:
        if getattr(request.user, "role", None) in {UserRole.ORGANIZER, UserRole.ADMIN}:
            return redirect("web:dashboard")
        return redirect("web:event_list")

    form = LoginForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            user, _ = account_services.authenticate_user(
                email=form.cleaned_data["email"],
                password=form.cleaned_data["password"],
            )
            auth_login(request, user)
            messages.success(request, f"Welcome back, {user.full_name}!")
            next_url = request.GET.get("next") or request.POST.get("next")
            if next_url:
                return redirect(next_url)
            if user.role in {UserRole.ORGANIZER, UserRole.ADMIN} or user.is_superuser:
                return redirect("web:dashboard")
            return redirect("web:event_list")
        except AuthenticationFailed:
            form.add_error(None, "Invalid email or password.")

    return render(
        request,
        "auth/login.html",
        {"form": form, "next": request.GET.get("next", "")},
    )


def register_view(request):
    """Register an ATTENDEE or ORGANIZER account via accounts.services (SCR-04)."""
    if request.user.is_authenticated:
        return redirect("web:event_list")

    form = RegisterForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            account_services.register_user(**form.cleaned_data)
            messages.success(
                request,
                "Account created successfully! Please sign in with your email and password.",
            )
            return redirect("web:login")
        except DomainError as exc:
            _attach_domain_errors_to_form(form, exc)

    return render(request, "auth/register.html", {"form": form})


@require_POST
def logout_view(request):
    """End browser session cleanly."""
    auth_logout(request)
    messages.info(request, "You have been logged out.")
    return redirect("web:event_list")


# ---------------------------------------------------------------------------
# Public Event Catalog & Detail Views (SCR-01, SCR-02)
# ---------------------------------------------------------------------------


def event_list_view(request):
    """Render public published event catalog with search & filters (SCR-01)."""
    qs = event_selectors.list_events_for_user(user=request.user).filter(
        status=EventStatus.PUBLISHED
    )

    search = request.GET.get("search", "").strip()
    if search:
        qs = qs.filter(
            Q(title__icontains=search)
            | Q(description__icontains=search)
            | Q(venue_name__icontains=search)
            | Q(venue_city__icontains=search)
        )

    event_filter = EventFilter(request.GET, queryset=qs)
    filtered_qs = event_filter.qs.order_by("start_date", "-created_at")

    paginator = Paginator(filtered_qs, 9)
    page_obj = paginator.get_page(request.GET.get("page"))

    return render(
        request,
        "events/event_list.html",
        {
            "page_obj": page_obj,
            "query_string": _pagination_query_string(request),
            "search": search,
            "city": request.GET.get("city", ""),
            "is_online": request.GET.get("is_online", ""),
            "has_available_seats": request.GET.get("has_available_seats", ""),
            "start_after": request.GET.get("start_after", ""),
        },
    )


def event_detail_view(request, event_id):
    """Render event details, multi-track agenda, and registration card (SCR-02)."""
    try:
        event = event_selectors.get_event_for_user(event_id=event_id, user=request.user)
    except NotFoundError as exc:
        raise Http404(exc.message) from exc

    tracks = event_selectors.list_tracks_for_event(event_id=event.id, user=request.user)
    sessions_qs = schedule_selectors.list_sessions_for_event(
        event_id=event.id,
        user=request.user,
    )

    selected_track = request.GET.get("track", "").strip()
    if selected_track == "plenary":
        sessions_qs = sessions_qs.filter(track__isnull=True)
    elif selected_track:
        sessions_qs = sessions_qs.filter(track_id=selected_track)

    active_registration = None
    if request.user.is_authenticated:
        active_registration = (
            reg_selectors.list_registrations_for_user(user=request.user)
            .filter(event_id=event.id, status__in=ACTIVE_REGISTRATION_STATUSES)
            .first()
        )

    is_owner = request.user.is_authenticated and event.owner_id == request.user.id
    is_open = event.status == EventStatus.PUBLISHED and event.end_date > timezone.now()
    capacity_pct = (
        min(round((event.registered_count / event.capacity) * 100), 100) if event.capacity else 0
    )

    return render(
        request,
        "events/event_detail.html",
        {
            "event": event,
            "tracks": tracks,
            "sessions": sessions_qs,
            "selected_track": selected_track,
            "active_registration": active_registration,
            "note_form": RegistrationNoteForm(),
            "is_owner": is_owner,
            "is_open": is_open,
            "capacity_pct": capacity_pct,
        },
    )


# ---------------------------------------------------------------------------
# Attendee Registration & Tickets Views (SCR-05)
# ---------------------------------------------------------------------------


@login_required
@require_POST
def register_event_view(request, event_id):
    """Register authenticated user for an event using atomic service lock."""
    form = RegistrationNoteForm(request.POST)
    notes = form.cleaned_data["notes"] if form.is_valid() else ""
    try:
        registration = reg_services.register_for_event(
            event_id=event_id,
            user=request.user,
            notes=notes,
        )
        messages.success(
            request,
            f"Registration confirmed! Your ticket code is {registration.ticket_code}.",
        )
        return redirect("web:my_tickets")
    except NotFoundError as exc:
        raise Http404(exc.message) from exc
    except (DomainError, ConflictError) as exc:
        messages.error(request, exc.message)
        return redirect("web:event_detail", event_id=event_id)


@login_required
def my_tickets_view(request):
    """Display the authenticated user's registrations and ticket passes (SCR-05)."""
    registrations = reg_selectors.list_registrations_for_user(user=request.user)
    status_filter = request.GET.get("status", "").strip().upper()
    if status_filter:
        registrations = registrations.filter(status=status_filter)

    return render(
        request,
        "registrations/my_tickets.html",
        {"registrations": registrations, "status_filter": status_filter},
    )


@login_required
@require_POST
def cancel_ticket_view(request, registration_id):
    """Cancel a REGISTERED ticket from My Tickets or Event Detail."""
    next_url = request.POST.get("next")
    try:
        reg = reg_services.cancel_registration(
            registration_id=registration_id,
            actor=request.user,
        )
        messages.success(
            request,
            f"Registration {reg.ticket_code} cancelled. Seat has been released.",
        )
    except NotFoundError as exc:
        raise Http404(exc.message) from exc
    except PermissionDeniedError:
        return render(request, "403.html", status=403)
    except DomainError as exc:
        messages.error(request, exc.message)

    if next_url:
        return redirect(next_url)
    return redirect("web:my_tickets")


# ---------------------------------------------------------------------------
# Organizer Console: Events (SCR-06, SCR-07)
# ---------------------------------------------------------------------------


@organizer_or_admin_required
def dashboard_view(request):
    """Organizer dashboard listing managed events and summary KPIs (SCR-06)."""
    qs = event_selectors.list_events_for_user(user=request.user)
    is_admin = getattr(request.user, "role", None) == UserRole.ADMIN or request.user.is_superuser
    if not is_admin:
        qs = qs.filter(owner_id=request.user.id)

    events = list(qs.order_by("-created_at"))
    total_events = len(events)
    published_count = sum(1 for e in events if e.status == EventStatus.PUBLISHED)
    total_attendees = sum(e.registered_count for e in events)

    return render(
        request,
        "dashboard/event_list.html",
        {
            "events": events,
            "total_events": total_events,
            "published_count": published_count,
            "total_attendees": total_attendees,
        },
    )


@organizer_or_admin_required
def event_create_view(request):
    """Create a new Event via events.services (SCR-07)."""
    form = EventForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        data = dict(form.cleaned_data)
        data["start_date"] = normalize_aware_datetime(data["start_date"])
        data["end_date"] = normalize_aware_datetime(data["end_date"])
        try:
            event = event_services.create_event(owner=request.user, **data)
            messages.success(request, f"Event '{event.title}' created.")
            return redirect("web:schedule_manager", event_id=event.id)
        except DomainError as exc:
            _attach_domain_errors_to_form(form, exc)

    return render(
        request,
        "dashboard/event_form.html",
        {"form": form, "is_edit": False},
    )


@organizer_or_admin_required
def event_edit_view(request, event_id):
    """Edit an existing Event enforcing ownership and capacity guard (SCR-07)."""
    try:
        event = event_selectors.get_event_for_user(event_id=event_id, user=request.user)
        event_services.ensure_can_manage_event(event=event, actor=request.user)
    except NotFoundError as exc:
        raise Http404(exc.message) from exc
    except PermissionDeniedError:
        return render(request, "403.html", status=403)

    if request.method == "POST":
        form = EventForm(request.POST, is_edit=True)
        if form.is_valid():
            data = dict(form.cleaned_data)
            data["start_date"] = normalize_aware_datetime(data["start_date"])
            data["end_date"] = normalize_aware_datetime(data["end_date"])
            try:
                updated = event_services.update_event(
                    event_id=event.id,
                    actor=request.user,
                    **data,
                )
                messages.success(request, f"Event '{updated.title}' updated.")
                return redirect("web:dashboard")
            except DomainError as exc:
                _attach_domain_errors_to_form(form, exc)
    else:
        local_tz = timezone.get_current_timezone()
        form = EventForm(
            is_edit=True,
            initial={
                "title": event.title,
                "description": event.description,
                "start_date": timezone.localtime(event.start_date, local_tz).strftime(
                    DATETIME_LOCAL_FORMAT
                ),
                "end_date": timezone.localtime(event.end_date, local_tz).strftime(
                    DATETIME_LOCAL_FORMAT
                ),
                "capacity": event.capacity,
                "is_online": event.is_online,
                "venue_name": event.venue_name,
                "venue_address": event.venue_address,
                "venue_city": event.venue_city,
                "online_url": event.online_url,
            },
        )

    return render(
        request,
        "dashboard/event_form.html",
        {"form": form, "event": event, "is_edit": True},
    )


@organizer_or_admin_required
@require_POST
def event_publish_view(request, event_id):
    """Publish a DRAFT event from dashboard."""
    try:
        event = event_services.publish_event(event_id=event_id, actor=request.user)
        messages.success(request, f"Event '{event.title}' is now PUBLISHED.")
    except NotFoundError as exc:
        raise Http404(exc.message) from exc
    except PermissionDeniedError:
        return render(request, "403.html", status=403)
    except DomainError as exc:
        messages.error(request, exc.message)
    return redirect("web:dashboard")


@organizer_or_admin_required
@require_POST
def event_cancel_view(request, event_id):
    """Cancel an event from dashboard."""
    try:
        event = event_services.cancel_event(event_id=event_id, actor=request.user)
        messages.warning(request, f"Event '{event.title}' has been CANCELLED.")
    except NotFoundError as exc:
        raise Http404(exc.message) from exc
    except PermissionDeniedError:
        return render(request, "403.html", status=403)
    except DomainError as exc:
        messages.error(request, exc.message)
    return redirect("web:dashboard")


@organizer_or_admin_required
@require_POST
def event_delete_view(request, event_id):
    """Delete an unattended event atomically or surface BR-04 conflict."""
    try:
        event_services.delete_event(event_id=event_id, actor=request.user)
        messages.success(request, "Event deleted permanently.")
    except NotFoundError as exc:
        raise Http404(exc.message) from exc
    except PermissionDeniedError:
        return render(request, "403.html", status=403)
    except DomainError as exc:
        messages.error(request, exc.message)
    return redirect("web:dashboard")


# ---------------------------------------------------------------------------
# Organizer Console: Tracks, Sessions & Speakers (SCR-08, SCR-09, MOD-03)
# ---------------------------------------------------------------------------


def _schedule_manager_context(request, event, *, track_form=None, session_form=None):
    tracks = list(event_selectors.list_tracks_for_event(event_id=event.id, user=request.user))
    sessions = list(
        schedule_selectors.list_sessions_for_event(event_id=event.id, user=request.user)
    )
    speakers = list(schedule_selectors.list_speakers())
    return {
        "event": event,
        "tracks": tracks,
        "sessions": sessions,
        "speakers": speakers,
        "track_form": track_form or TrackForm(),
        "session_form": session_form or SessionForm(tracks=tracks, speakers=speakers),
    }


@organizer_or_admin_required
def schedule_manager_view(request, event_id):
    """Manage tracks and schedule conflict-free sessions for an event (SCR-08)."""
    try:
        event = event_selectors.get_event_for_user(event_id=event_id, user=request.user)
        event_services.ensure_can_manage_event(event=event, actor=request.user)
    except NotFoundError as exc:
        raise Http404(exc.message) from exc
    except PermissionDeniedError:
        return render(request, "403.html", status=403)

    return render(
        request,
        "schedules/schedule_manager.html",
        _schedule_manager_context(request, event),
    )


@organizer_or_admin_required
@require_POST
def track_create_view(request, event_id):
    """Add a track to an event from SCR-08 preserving errors if BR-06 fails."""
    try:
        event = event_selectors.get_event_for_user(event_id=event_id, user=request.user)
        event_services.ensure_can_manage_event(event=event, actor=request.user)
    except NotFoundError as exc:
        raise Http404(exc.message) from exc
    except PermissionDeniedError:
        return render(request, "403.html", status=403)

    form = TrackForm(request.POST)
    if form.is_valid():
        try:
            track = event_services.create_track(
                event_id=event.id,
                actor=request.user,
                **form.cleaned_data,
            )
            messages.success(request, f"Track '{track.name}' added.")
            return redirect("web:schedule_manager", event_id=event.id)
        except DomainError as exc:
            _attach_domain_errors_to_form(form, exc)

    return render(
        request,
        "schedules/schedule_manager.html",
        _schedule_manager_context(request, event, track_form=form),
        status=400 if form.errors else 200,
    )


@organizer_or_admin_required
@require_POST
def track_delete_view(request, track_id):
    """Delete a track and redirect back to its event's schedule manager."""
    try:
        track = event_selectors.get_track_for_user(track_id=track_id, user=request.user)
        event_id = track.event_id
        event_services.delete_track(track_id=track_id, actor=request.user)
        messages.success(request, f"Track '{track.name}' deleted.")
        return redirect("web:schedule_manager", event_id=event_id)
    except NotFoundError as exc:
        raise Http404(exc.message) from exc
    except PermissionDeniedError:
        return render(request, "403.html", status=403)


@organizer_or_admin_required
@require_POST
def session_create_view(request, event_id):
    """Schedule a session from SCR-08 preserving inputs on BR-07..BR-10 conflict."""
    try:
        event = event_selectors.get_event_for_user(event_id=event_id, user=request.user)
        event_services.ensure_can_manage_event(event=event, actor=request.user)
    except NotFoundError as exc:
        raise Http404(exc.message) from exc
    except PermissionDeniedError:
        return render(request, "403.html", status=403)

    tracks = list(event_selectors.list_tracks_for_event(event_id=event.id, user=request.user))
    speakers = list(schedule_selectors.list_speakers())
    form = SessionForm(request.POST, tracks=tracks, speakers=speakers)

    if form.is_valid():
        data = dict(form.cleaned_data)
        track_val = data.pop("track") or None
        try:
            session = schedule_services.create_session(
                event_id=event.id,
                actor=request.user,
                track_id=track_val,
                title=data["title"],
                description=data["description"],
                session_type=data["session_type"],
                start_time=normalize_aware_datetime(data["start_time"]),
                end_time=normalize_aware_datetime(data["end_time"]),
                room_name=data["room_name"],
                speaker_ids=data["speaker_ids"],
            )
            messages.success(request, f"Session '{session.title}' scheduled.")
            return redirect("web:schedule_manager", event_id=event.id)
        except DomainError as exc:
            _attach_domain_errors_to_form(form, exc)

    return render(
        request,
        "schedules/schedule_manager.html",
        _schedule_manager_context(request, event, session_form=form),
        status=409
        if any(
            "overlap" in str(e).lower() or "scheduled" in str(e).lower()
            for e in form.errors.values()
        )
        else 400,
    )


@organizer_or_admin_required
def session_edit_view(request, session_id):
    """Edit an existing session and re-verify conflict constraints."""
    try:
        session = schedule_selectors.get_session_for_user(session_id=session_id, user=request.user)
        event_services.ensure_can_manage_event(event=session.event, actor=request.user)
    except NotFoundError as exc:
        raise Http404(exc.message) from exc
    except PermissionDeniedError:
        return render(request, "403.html", status=403)

    tracks = list(
        event_selectors.list_tracks_for_event(event_id=session.event_id, user=request.user)
    )
    speakers = list(schedule_selectors.list_speakers())

    if request.method == "POST":
        form = SessionForm(request.POST, tracks=tracks, speakers=speakers)
        if form.is_valid():
            data = dict(form.cleaned_data)
            track_val = data.pop("track") or None
            try:
                updated = schedule_services.update_session(
                    session_id=session.id,
                    actor=request.user,
                    track_id=track_val,
                    title=data["title"],
                    description=data["description"],
                    session_type=data["session_type"],
                    start_time=normalize_aware_datetime(data["start_time"]),
                    end_time=normalize_aware_datetime(data["end_time"]),
                    room_name=data["room_name"],
                    speaker_ids=data["speaker_ids"],
                )
                messages.success(request, f"Session '{updated.title}' updated.")
                return redirect("web:schedule_manager", event_id=session.event_id)
            except DomainError as exc:
                _attach_domain_errors_to_form(form, exc)
    else:
        local_tz = timezone.get_current_timezone()
        form = SessionForm(
            tracks=tracks,
            speakers=speakers,
            initial={
                "title": session.title,
                "track": str(session.track_id) if session.track_id else "",
                "session_type": session.session_type,
                "start_time": timezone.localtime(session.start_time, local_tz).strftime(
                    DATETIME_LOCAL_FORMAT
                ),
                "end_time": timezone.localtime(session.end_time, local_tz).strftime(
                    DATETIME_LOCAL_FORMAT
                ),
                "room_name": session.room_name,
                "description": session.description,
                "speaker_ids": [str(s.id) for s in session.speakers.all()],
            },
        )

    return render(
        request,
        "schedules/session_edit.html",
        {"form": form, "session": session, "event": session.event},
    )


@organizer_or_admin_required
@require_POST
def session_delete_view(request, session_id):
    """Delete a scheduled session."""
    try:
        session = schedule_selectors.get_session_for_user(session_id=session_id, user=request.user)
        event_id = session.event_id
        schedule_services.delete_session(session_id=session_id, actor=request.user)
        messages.success(request, f"Session '{session.title}' deleted.")
        return redirect("web:schedule_manager", event_id=event_id)
    except NotFoundError as exc:
        raise Http404(exc.message) from exc
    except PermissionDeniedError:
        return render(request, "403.html", status=403)


@organizer_or_admin_required
def speaker_list_view(request):
    """List speakers and handle speaker creation (SCR-09)."""
    form = SpeakerForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            speaker = schedule_services.create_speaker(owner=request.user, **form.cleaned_data)
            messages.success(request, f"Speaker '{speaker.name}' added.")
            return redirect("web:speaker_list")
        except DomainError as exc:
            _attach_domain_errors_to_form(form, exc)

    speakers = schedule_selectors.list_speakers()
    return render(
        request,
        "schedules/speaker_list.html",
        {"speakers": speakers, "form": form},
    )


@organizer_or_admin_required
def speaker_edit_view(request, speaker_id):
    """Edit an existing speaker profile enforcing ownership."""
    try:
        speaker = schedule_selectors.get_speaker_by_id(speaker_id=speaker_id)
        schedule_services.ensure_can_manage_speaker(speaker=speaker, actor=request.user)
    except NotFoundError as exc:
        raise Http404(exc.message) from exc
    except PermissionDeniedError:
        return render(request, "403.html", status=403)

    if request.method == "POST":
        form = SpeakerForm(request.POST)
        if form.is_valid():
            try:
                updated = schedule_services.update_speaker(
                    speaker_id=speaker.id,
                    actor=request.user,
                    **form.cleaned_data,
                )
                messages.success(request, f"Speaker '{updated.name}' updated.")
                return redirect("web:speaker_list")
            except DomainError as exc:
                _attach_domain_errors_to_form(form, exc)
    else:
        form = SpeakerForm(
            initial={
                "name": speaker.name,
                "email": speaker.email,
                "title": speaker.title,
                "organization": speaker.organization,
                "linkedin_url": speaker.linkedin_url,
                "bio": speaker.bio,
            }
        )

    return render(
        request,
        "schedules/speaker_edit.html",
        {"form": form, "speaker": speaker},
    )


@organizer_or_admin_required
@require_POST
def speaker_delete_view(request, speaker_id):
    """Delete a speaker profile."""
    try:
        schedule_services.delete_speaker(speaker_id=speaker_id, actor=request.user)
        messages.success(request, "Speaker deleted.")
        return redirect("web:speaker_list")
    except NotFoundError as exc:
        raise Http404(exc.message) from exc
    except PermissionDeniedError:
        return render(request, "403.html", status=403)


# ---------------------------------------------------------------------------
# Organizer Console: Attendee Roster & Check-In (SCR-10)
# ---------------------------------------------------------------------------


@organizer_or_admin_required
def attendee_roster_view(request, event_id):
    """Display event attendee roster with search/status filter and check-in (SCR-10)."""
    try:
        event = event_selectors.get_event_for_user(event_id=event_id, user=request.user)
        registrations = reg_selectors.list_registrations_for_event(
            event_id=event.id,
            actor=request.user,
        )
    except NotFoundError as exc:
        raise Http404(exc.message) from exc
    except PermissionDeniedError:
        return render(request, "403.html", status=403)

    status_filter = request.GET.get("status", "").strip().upper()
    if status_filter:
        registrations = registrations.filter(status=status_filter)

    search = request.GET.get("search", "").strip()
    if search:
        registrations = registrations.filter(
            Q(user__full_name__icontains=search)
            | Q(user__email__icontains=search)
            | Q(ticket_code__icontains=search)
        )

    return render(
        request,
        "registrations/attendee_roster.html",
        {
            "event": event,
            "registrations": registrations,
            "status_filter": status_filter,
            "search": search,
        },
    )


@organizer_or_admin_required
@require_POST
def attendee_check_in_view(request, registration_id):
    """Mark a registered attendee as CHECKED_IN."""
    try:
        reg = reg_services.check_in_registration(
            registration_id=registration_id,
            actor=request.user,
        )
        messages.success(request, f"{reg.user.full_name} ({reg.ticket_code}) checked in.")
        return redirect("web:attendee_roster", event_id=reg.event_id)
    except NotFoundError as exc:
        raise Http404(exc.message) from exc
    except PermissionDeniedError:
        return render(request, "403.html", status=403)
    except DomainError as exc:
        messages.error(request, exc.message)
        reg = reg_selectors.get_registration_by_id(registration_id=registration_id)
        return redirect("web:attendee_roster", event_id=reg.event_id)


@organizer_or_admin_required
@require_POST
def attendee_cancel_view(request, registration_id):
    """Cancel an attendee registration from the organizer roster."""
    try:
        reg = reg_services.cancel_registration(
            registration_id=registration_id,
            actor=request.user,
        )
        messages.warning(request, f"Registration {reg.ticket_code} cancelled.")
        return redirect("web:attendee_roster", event_id=reg.event_id)
    except NotFoundError as exc:
        raise Http404(exc.message) from exc
    except PermissionDeniedError:
        return render(request, "403.html", status=403)
    except DomainError as exc:
        messages.error(request, exc.message)
        reg = reg_selectors.get_registration_by_id(registration_id=registration_id)
        return redirect("web:attendee_roster", event_id=reg.event_id)
