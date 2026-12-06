"""Django Forms for Mindovent Web Portal (pure input validation; zero ORM writes)."""

from django import forms
from django.utils import timezone

from apps.accounts.models import UserRole
from apps.events.models import EventStatus
from apps.schedules.models import SessionType

DATETIME_LOCAL_FORMAT = "%Y-%m-%dT%H:%M"


class TailwindFormMixin:
    """Apply consistent Shadcn/Mindo Tailwind classes to form widgets."""

    def _apply_tailwind_classes(self) -> None:
        for field in self.fields.values():
            widget = field.widget
            if isinstance(widget, forms.CheckboxInput):
                widget.attrs.setdefault(
                    "class",
                    "h-4 w-4 rounded border-slate-300 text-mindo-500 focus:ring-mindo-500",
                )
            elif isinstance(widget, forms.SelectMultiple):
                widget.attrs.setdefault("class", "select-field min-h-[110px]")
            elif isinstance(widget, forms.Select):
                widget.attrs.setdefault("class", "select-field")
            elif isinstance(widget, forms.Textarea):
                widget.attrs.setdefault("class", "input-field")
                widget.attrs.setdefault("rows", 3)
            else:
                existing = widget.attrs.get("class", "")
                if "input-field" not in existing:
                    widget.attrs["class"] = f"input-field {existing}".strip()


def normalize_aware_datetime(value):
    """Ensure datetime-local form values are timezone-aware."""
    if value is not None and timezone.is_naive(value):
        return timezone.make_aware(value, timezone.get_current_timezone())
    return value


class LoginForm(TailwindFormMixin, forms.Form):
    """Web login form."""

    email = forms.EmailField(
        max_length=254,
        widget=forms.EmailInput(attrs={"placeholder": "you@company.com", "autocomplete": "email"}),
    )
    password = forms.CharField(
        widget=forms.PasswordInput(
            attrs={"placeholder": "••••••••", "autocomplete": "current-password"}
        )
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_tailwind_classes()


class RegisterForm(TailwindFormMixin, forms.Form):
    """Web self-registration form (ATTENDEE or ORGANIZER only)."""

    full_name = forms.CharField(
        min_length=2,
        max_length=150,
        widget=forms.TextInput(attrs={"placeholder": "Alex Developer"}),
    )
    email = forms.EmailField(
        max_length=254,
        widget=forms.EmailInput(attrs={"placeholder": "alex@mindo.io"}),
    )
    password = forms.CharField(
        min_length=8,
        widget=forms.PasswordInput(attrs={"placeholder": "Minimum 8 characters"}),
    )
    role = forms.ChoiceField(
        choices=[
            (UserRole.ATTENDEE, "Attendee — Discover & attend conferences"),
            (UserRole.ORGANIZER, "Organizer — Host & schedule events"),
        ],
        initial=UserRole.ATTENDEE,
    )
    organization = forms.CharField(
        required=False,
        max_length=150,
        widget=forms.TextInput(attrs={"placeholder": "Optional company or community"}),
    )
    bio = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={"placeholder": "Short bio (optional)"}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_tailwind_classes()


class EventForm(TailwindFormMixin, forms.Form):
    """Create/Edit Event form supporting both physical venues and online URLs."""

    title = forms.CharField(
        min_length=3,
        max_length=200,
        widget=forms.TextInput(attrs={"placeholder": "e.g., DjangoCon Nusantara 2026"}),
    )
    description = forms.CharField(
        required=False,
        widget=forms.Textarea(
            attrs={"placeholder": "Describe conference goals, audience, and topics"}
        ),
    )
    start_date = forms.DateTimeField(
        input_formats=[DATETIME_LOCAL_FORMAT, "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"],
        widget=forms.DateTimeInput(
            format=DATETIME_LOCAL_FORMAT,
            attrs={"type": "datetime-local"},
        ),
    )
    end_date = forms.DateTimeField(
        input_formats=[DATETIME_LOCAL_FORMAT, "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"],
        widget=forms.DateTimeInput(
            format=DATETIME_LOCAL_FORMAT,
            attrs={"type": "datetime-local"},
        ),
    )
    capacity = forms.IntegerField(min_value=1, initial=100)
    status = forms.ChoiceField(
        choices=[
            (EventStatus.DRAFT, "Draft (Private until published)"),
            (EventStatus.PUBLISHED, "Published (Open for discovery)"),
        ],
        required=False,
        initial=EventStatus.DRAFT,
    )
    is_online = forms.BooleanField(
        required=False,
        label="This is an online / virtual event",
        widget=forms.CheckboxInput(attrs={"data-online-toggle": "true"}),
    )
    venue_name = forms.CharField(
        required=False,
        max_length=200,
        widget=forms.TextInput(attrs={"placeholder": "e.g., Mindo Convention Hall"}),
    )
    venue_address = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={"placeholder": "Street address, building, floor"}),
    )
    venue_city = forms.CharField(
        required=False,
        max_length=100,
        widget=forms.TextInput(attrs={"placeholder": "e.g., Jakarta"}),
    )
    online_url = forms.URLField(
        required=False,
        max_length=500,
        assume_scheme="https",
        widget=forms.URLInput(attrs={"placeholder": "https://stream.mindovent.dev/live"}),
    )

    def __init__(self, *args, is_edit: bool = False, **kwargs):
        super().__init__(*args, **kwargs)
        if is_edit:
            self.fields.pop("status", None)
        self._apply_tailwind_classes()


class TrackForm(TailwindFormMixin, forms.Form):
    """Create Track form within an event schedule workspace."""

    name = forms.CharField(
        min_length=2,
        max_length=120,
        widget=forms.TextInput(attrs={"placeholder": "e.g., Backend Architecture"}),
    )
    room_name = forms.CharField(
        required=False,
        max_length=120,
        widget=forms.TextInput(attrs={"placeholder": "e.g., Hall A"}),
    )
    color_code = forms.CharField(
        max_length=7,
        initial="#3E8E97",
        widget=forms.TextInput(attrs={"type": "color", "class": "h-10 w-16 p-1"}),
    )
    description = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={"placeholder": "Optional track focus"}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_tailwind_classes()


class SpeakerForm(TailwindFormMixin, forms.Form):
    """Create/Edit Speaker profile form."""

    name = forms.CharField(
        min_length=2,
        max_length=150,
        widget=forms.TextInput(attrs={"placeholder": "Dr. Grace Hopper"}),
    )
    email = forms.EmailField(
        max_length=254,
        widget=forms.EmailInput(attrs={"placeholder": "speaker@company.com"}),
    )
    title = forms.CharField(
        required=False,
        max_length=150,
        widget=forms.TextInput(attrs={"placeholder": "Principal Systems Architect"}),
    )
    organization = forms.CharField(
        required=False,
        max_length=150,
        widget=forms.TextInput(attrs={"placeholder": "Mindo Engineering"}),
    )
    linkedin_url = forms.URLField(
        required=False,
        max_length=500,
        assume_scheme="https",
        widget=forms.URLInput(attrs={"placeholder": "https://linkedin.com/in/..."}),
    )
    bio = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={"placeholder": "Speaker background and expertise"}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_tailwind_classes()


class SessionForm(TailwindFormMixin, forms.Form):
    """Create/Edit Session form with dynamic Event Track and Speaker choices."""

    title = forms.CharField(
        min_length=3,
        max_length=200,
        widget=forms.TextInput(attrs={"placeholder": "Zero-Downtime Django Migrations"}),
    )
    track = forms.ChoiceField(required=False, choices=[("", "Plenary (All Tracks)")])
    session_type = forms.ChoiceField(choices=SessionType.choices, initial=SessionType.TALK)
    start_time = forms.DateTimeField(
        input_formats=[DATETIME_LOCAL_FORMAT, "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"],
        widget=forms.DateTimeInput(
            format=DATETIME_LOCAL_FORMAT,
            attrs={"type": "datetime-local"},
        ),
    )
    end_time = forms.DateTimeField(
        input_formats=[DATETIME_LOCAL_FORMAT, "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"],
        widget=forms.DateTimeInput(
            format=DATETIME_LOCAL_FORMAT,
            attrs={"type": "datetime-local"},
        ),
    )
    room_name = forms.CharField(
        required=False,
        max_length=120,
        widget=forms.TextInput(attrs={"placeholder": "Optional room override"}),
    )
    speaker_ids = forms.MultipleChoiceField(required=False, choices=[])
    description = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={"placeholder": "Session abstract"}),
    )

    def __init__(self, *args, tracks=None, speakers=None, **kwargs):
        super().__init__(*args, **kwargs)
        track_choices = [("", "Plenary (All Tracks)")]
        if tracks is not None:
            track_choices.extend(
                [(str(t.id), f"{t.name} ({t.room_name or 'No room'})") for t in tracks]
            )
        self.fields["track"].choices = track_choices

        speaker_choices = []
        if speakers is not None:
            speaker_choices = [
                (
                    str(s.id),
                    f"{s.name} — {s.organization}" if s.organization else s.name,
                )
                for s in speakers
            ]
        self.fields["speaker_ids"].choices = speaker_choices
        self._apply_tailwind_classes()


class RegistrationNoteForm(TailwindFormMixin, forms.Form):
    """Optional attendee notes submitted during event registration."""

    notes = forms.CharField(
        required=False,
        max_length=1000,
        widget=forms.Textarea(
            attrs={
                "rows": 2,
                "placeholder": "Optional dietary or accessibility notes...",
            }
        ),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_tailwind_classes()
