from typing import Optional, Tuple

from app.extensions import db
from app.models import Event, Registration, User, now_ist


def process_checkin(
    token: str, actor: User, expected_event_id: Optional[int] = None
) -> Tuple[str, str, Optional[Registration]]:
    """
    Validate a ticket token and mark check-in once (open until the event ends).
    Returns (outcome_code, message, registration_or_none).
    outcome_code is one of: 'success', 'duplicate', 'invalid', 'forbidden', 'not_confirmed'.
    """
    cleaned = (token or "").strip()
    if not cleaned:
        return "invalid", "Please enter or scan a ticket code.", None

    reg = Registration.query.filter_by(ticket_token=cleaned).first()
    if not reg:
        return "invalid", "Invalid ticket code. No matching registration found.", None

    event: Event = reg.event
    if expected_event_id is not None and event.id != expected_event_id:
        return (
            "invalid",
            f"Ticket belongs to '{event.title}', not the selected event.",
            reg,
        )

    if not actor.is_admin and event.organizer_id != actor.id:
        return (
            "forbidden",
            "You can only check in attendees for your own club events.",
            None,
        )

    if event.is_past:
        return (
            "not_confirmed",
            f"Check-in closed after '{event.title}' ended.",
            reg,
        )

    if reg.status == "waitlisted":
        return (
            "not_confirmed",
            f"{reg.user.name} is still on the waitlist and does not have a confirmed seat.",
            reg,
        )

    if reg.status == "cancelled":
        return (
            "not_confirmed",
            f"This registration for {reg.user.name} was cancelled.",
            reg,
        )

    if reg.checked_in_at is not None:
        checked_str = reg.checked_in_at.strftime("%d %b %Y, %I:%M %p")
        return (
            "duplicate",
            f"Already checked in: {reg.user.name} ({reg.user.usn or reg.user.email}) at {checked_str}.",
            reg,
        )

    reg.checked_in_at = now_ist()
    db.session.commit()
    return (
        "success",
        f"Checked in {reg.user.name} ({reg.user.usn or reg.user.email}) for {event.title}!",
        reg,
    )
