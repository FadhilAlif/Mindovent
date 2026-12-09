"""Business logic and conflict-prevention services for Speakers and Sessions."""

from uuid import UUID

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.accounts.models import UserRole
from apps.common.exceptions import (
    ConflictError,
    NotFoundError,
    PermissionDeniedError,
    ValidationDomainError,
)
from apps.events.models import Event, Track
from apps.events.services import ensure_can_manage_event
from apps.schedules.models import Session, SessionType, Speaker

_UNSET = object()


def _ensure_organizer_or_admin(*, actor) -> None:
    if not actor or not actor.is_authenticated:
        raise PermissionDeniedError("Authentication is required.")
    is_privileged = (
        getattr(actor, "role", None) in {UserRole.ORGANIZER, UserRole.ADMIN} or actor.is_superuser
    )
    if not is_privileged:
        raise PermissionDeniedError("Only organizers or admins can manage speakers.")


def ensure_can_manage_speaker(*, speaker: Speaker, actor) -> None:
    """Enforce BR-05 ownership check on Speaker mutations."""
    if not actor or not actor.is_authenticated:
        raise PermissionDeniedError("Authentication is required.")
    if getattr(actor, "role", None) == UserRole.ADMIN or actor.is_superuser:
        return
    if speaker.owner_id != actor.id:
        raise PermissionDeniedError("You do not have permission to manage this speaker.")


def create_speaker(
    *,
    owner,
    name: str,
    email: str,
    title: str = "",
    organization: str = "",
    bio: str = "",
    linkedin_url: str = "",
) -> Speaker:
    """Create a reusable speaker profile."""
    _ensure_organizer_or_admin(actor=owner)
    cleaned_name = name.strip()
    if len(cleaned_name) < 2:
        raise ValidationDomainError(
            "Speaker name must be at least 2 characters long.",
            details={"name": ["Ensure this field has at least 2 characters."]},
        )

    return Speaker.objects.create(
        owner=owner,
        name=cleaned_name,
        email=email.strip().lower(),
        title=title.strip(),
        organization=organization.strip(),
        bio=bio.strip(),
        linkedin_url=linkedin_url.strip(),
    )


def update_speaker(
    *,
    speaker_id: UUID | str,
    actor,
    name: str | object = _UNSET,
    email: str | object = _UNSET,
    title: str | object = _UNSET,
    organization: str | object = _UNSET,
    bio: str | object = _UNSET,
    linkedin_url: str | object = _UNSET,
) -> Speaker:
    """Update a speaker profile after verifying ownership."""
    with transaction.atomic():
        speaker = Speaker.objects.select_for_update().filter(id=speaker_id).first()
        if speaker is None:
            raise NotFoundError("Speaker was not found.")

        ensure_can_manage_speaker(speaker=speaker, actor=actor)

        new_name = speaker.name if name is _UNSET else str(name).strip()
        if len(new_name) < 2:
            raise ValidationDomainError(
                "Speaker name must be at least 2 characters long.",
                details={"name": ["Ensure this field has at least 2 characters."]},
            )

        speaker.name = new_name
        if email is not _UNSET:
            speaker.email = str(email).strip().lower()
        if title is not _UNSET:
            speaker.title = str(title).strip()
        if organization is not _UNSET:
            speaker.organization = str(organization).strip()
        if bio is not _UNSET:
            speaker.bio = str(bio).strip()
        if linkedin_url is not _UNSET:
            speaker.linkedin_url = str(linkedin_url).strip()
        speaker.save()

    return speaker


def delete_speaker(*, speaker_id: UUID | str, actor) -> None:
    """Delete a speaker profile after verifying ownership."""
    with transaction.atomic():
        speaker = Speaker.objects.select_for_update().filter(id=speaker_id).first()
        if speaker is None:
            raise NotFoundError("Speaker was not found.")
        ensure_can_manage_speaker(speaker=speaker, actor=actor)
        speaker.delete()


def _resolve_track(*, event: Event, track_id: UUID | str | None) -> Track | None:
    if track_id is None:
        return None
    track = Track.objects.filter(id=track_id).first()
    if track is None:
        raise ValidationDomainError(
            "Specified track does not exist.",
            details={"track": ["Track was not found."]},
        )
    if track.event_id != event.id:
        raise ValidationDomainError(
            "Track does not belong to this event.",
            details={"track": ["Track must belong to the same event as the session."]},
        )
    return track


def _resolve_speakers(*, speaker_ids: list[UUID | str]) -> list[Speaker]:
    if not speaker_ids:
        return []
    unique_ids = list(dict.fromkeys(speaker_ids))
    speakers = list(Speaker.objects.filter(id__in=unique_ids))
    if len(speakers) != len(unique_ids):
        found_ids = {str(s.id) for s in speakers}
        missing = [str(sid) for sid in unique_ids if str(sid) not in found_ids]
        raise ValidationDomainError(
            "One or more speakers were not found.",
            details={"speaker_ids": [f"Unknown speaker IDs: {', '.join(missing)}"]},
        )
    return speakers


def _validate_session_boundaries(
    *,
    event: Event,
    title: str,
    session_type: str,
    start_time,
    end_time,
) -> None:
    errors: dict[str, list[str]] = {}
    if len(title.strip()) < 3:
        errors["title"] = ["Title must be at least 3 characters long."]
    if session_type not in SessionType.values:
        errors["session_type"] = ["Invalid session type."]
    if start_time is None or end_time is None or end_time <= start_time:
        errors["end_time"] = ["Session end_time must be after start_time."]
    else:
        if start_time < event.start_date or end_time > event.end_date:
            errors["start_time"] = [
                "Session times must fall within the parent event start_date and end_date."
            ]
    if errors:
        raise ValidationDomainError("Session data failed validation.", details=errors)


def _check_scheduling_conflicts(
    *,
    event: Event,
    track: Track | None,
    start_time,
    end_time,
    speakers: list[Speaker],
    exclude_session_id: UUID | None = None,
) -> None:
    # BR-08 (Track overlap) and BR-09 (Plenary overlap)
    if track is not None:
        overlap_qs = Session.objects.filter(
            track=track,
            start_time__lt=end_time,
            end_time__gt=start_time,
        )
        if exclude_session_id is not None:
            overlap_qs = overlap_qs.exclude(id=exclude_session_id)
        conflict = overlap_qs.first()
        if conflict is not None:
            raise ConflictError(
                "Session overlaps with an existing session on this track.",
                code="SCHEDULING_CONFLICT",
                details={
                    "track": [
                        f"Time slot overlaps with '{conflict.title}' "
                        f"({timezone.localtime(conflict.start_time).isoformat()} - "
                        f"{timezone.localtime(conflict.end_time).isoformat()})."
                    ]
                },
            )
    else:
        plenary_qs = Session.objects.filter(
            event=event,
            track__isnull=True,
            start_time__lt=end_time,
            end_time__gt=start_time,
        )
        if exclude_session_id is not None:
            plenary_qs = plenary_qs.exclude(id=exclude_session_id)
        conflict = plenary_qs.first()
        if conflict is not None:
            raise ConflictError(
                "Plenary session overlaps with another plenary session in this event.",
                code="SCHEDULING_CONFLICT",
                details={
                    "start_time": [
                        f"Plenary slot overlaps with '{conflict.title}' "
                        f"({timezone.localtime(conflict.start_time).isoformat()} - "
                        f"{timezone.localtime(conflict.end_time).isoformat()})."
                    ]
                },
            )

    # BR-10 (Speaker double-booking across tracks and events)
    if speakers:
        speaker_ids = [s.id for s in speakers]
        speaker_qs = (
            Session.objects.filter(
                speakers__id__in=speaker_ids,
                start_time__lt=end_time,
                end_time__gt=start_time,
            )
            .prefetch_related("speakers")
            .distinct()
        )
        if exclude_session_id is not None:
            speaker_qs = speaker_qs.exclude(id=exclude_session_id)
        conflicting_session = speaker_qs.first()
        if conflicting_session is not None:
            conflicting_names = [
                s.name for s in conflicting_session.speakers.all() if s.id in set(speaker_ids)
            ]
            label = ", ".join(conflicting_names) or "Speaker"
            raise ConflictError(
                f"{label} is already scheduled for overlapping session "
                f"'{conflicting_session.title}'.",
                code="SPEAKER_CONFLICT",
                details={
                    "speaker_ids": [
                        f"{label} has an overlapping session '{conflicting_session.title}'."
                    ]
                },
            )


def create_session(
    *,
    event_id: UUID | str,
    actor,
    title: str,
    start_time,
    end_time,
    track_id: UUID | str | None = None,
    description: str = "",
    session_type: str = SessionType.TALK,
    room_name: str = "",
    speaker_ids: list[UUID | str] | None = None,
) -> Session:
    """Schedule a new session enforcing BR-05 and BR-07..BR-10."""
    with transaction.atomic():
        event = Event.objects.select_for_update().filter(id=event_id).first()
        if event is None:
            raise NotFoundError("Event was not found.")

        ensure_can_manage_event(event=event, actor=actor)
        track = _resolve_track(event=event, track_id=track_id)
        speakers = _resolve_speakers(speaker_ids=speaker_ids or [])

        _validate_session_boundaries(
            event=event,
            title=title,
            session_type=session_type,
            start_time=start_time,
            end_time=end_time,
        )
        _check_scheduling_conflicts(
            event=event,
            track=track,
            start_time=start_time,
            end_time=end_time,
            speakers=speakers,
        )

        try:
            session = Session.objects.create(
                event=event,
                track=track,
                title=title.strip(),
                description=description.strip(),
                session_type=session_type,
                start_time=start_time,
                end_time=end_time,
                room_name=room_name.strip(),
            )
        except IntegrityError as exc:
            raise ConflictError(
                "Session overlaps with an existing scheduled session.",
                code="SCHEDULING_CONFLICT",
            ) from exc

        if speakers:
            session.speakers.set(speakers)

    return session


def update_session(
    *,
    session_id: UUID | str,
    actor,
    track_id: UUID | str | None | object = _UNSET,
    title: str | object = _UNSET,
    description: str | object = _UNSET,
    session_type: str | object = _UNSET,
    start_time: object = _UNSET,
    end_time: object = _UNSET,
    room_name: str | object = _UNSET,
    speaker_ids: list[UUID | str] | object = _UNSET,
) -> Session:
    """Update a scheduled session and re-verify BR-07..BR-10 atomically."""
    with transaction.atomic():
        session = (
            Session.objects.select_related("event", "track")
            .prefetch_related("speakers")
            .filter(id=session_id)
            .first()
        )
        if session is None:
            raise NotFoundError("Session was not found.")

        # Lock parent event to serialize concurrent schedule mutations on the same event
        event = Event.objects.select_for_update().get(id=session.event_id)
        ensure_can_manage_event(event=event, actor=actor)

        new_track = (
            session.track if track_id is _UNSET else _resolve_track(event=event, track_id=track_id)
        )
        new_title = session.title if title is _UNSET else str(title).strip()
        new_description = session.description if description is _UNSET else str(description).strip()
        new_type = session.session_type if session_type is _UNSET else str(session_type)
        new_start = session.start_time if start_time is _UNSET else start_time
        new_end = session.end_time if end_time is _UNSET else end_time
        new_room = session.room_name if room_name is _UNSET else str(room_name).strip()
        new_speakers = (
            list(session.speakers.all())
            if speaker_ids is _UNSET
            else _resolve_speakers(speaker_ids=speaker_ids)
        )

        _validate_session_boundaries(
            event=event,
            title=new_title,
            session_type=new_type,
            start_time=new_start,
            end_time=new_end,
        )
        _check_scheduling_conflicts(
            event=event,
            track=new_track,
            start_time=new_start,
            end_time=new_end,
            speakers=new_speakers,
            exclude_session_id=session.id,
        )

        session.track = new_track
        session.title = new_title
        session.description = new_description
        session.session_type = new_type
        session.start_time = new_start
        session.end_time = new_end
        session.room_name = new_room

        try:
            session.save()
        except IntegrityError as exc:
            raise ConflictError(
                "Session overlaps with an existing scheduled session.",
                code="SCHEDULING_CONFLICT",
            ) from exc

        if speaker_ids is not _UNSET:
            session.speakers.set(new_speakers)

    return session


def delete_session(*, session_id: UUID | str, actor) -> None:
    """Delete a scheduled session after verifying event ownership."""
    with transaction.atomic():
        session = (
            Session.objects.select_for_update()
            .select_related("event")
            .filter(id=session_id)
            .first()
        )
        if session is None:
            raise NotFoundError("Session was not found.")
        ensure_can_manage_event(event=session.event, actor=actor)
        session.delete()
