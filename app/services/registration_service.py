import io
import secrets
from typing import Optional, Tuple

import qrcode
from app.extensions import db
from app.models import Event, Registration, User, now_ist


def get_user_registration(user_id: int, event_id: int) -> Optional[Registration]:
    """Return any existing registration record for (user, event)."""
    return Registration.query.filter_by(user_id=user_id, event_id=event_id).first()


def register_for_event(user: User, event: Event) -> Tuple[Optional[Registration], str, bool]:
    """
    Register user for event before start time, placing them on the waitlist if full.
    Returns (registration, message, success_bool).
    """
    if event.status != "approved" or event.has_started:
        return None, "Registration is closed for this event.", False

    existing = get_user_registration(user.id, event.id)
    if existing and existing.status in ("registered", "waitlisted"):
        return existing, f"You are already {existing.status} for this event.", False

    active_count = (
        Registration.query.filter_by(event_id=event.id, status="registered").count()
    )
    new_status = "registered" if active_count < event.capacity else "waitlisted"

    now = now_ist()
    if existing:
        existing.status = new_status
        existing.ticket_token = secrets.token_urlsafe(24)
        existing.registered_at = now
        existing.checked_in_at = None
        reg = existing
    else:
        reg = Registration(
            user_id=user.id,
            event_id=event.id,
            status=new_status,
            ticket_token=secrets.token_urlsafe(24),
            registered_at=now,
        )
        db.session.add(reg)

    db.session.commit()
    if new_status == "registered":
        return reg, "Seat confirmed! Your QR ticket is ready.", True
    return reg, "Event is at full capacity. You have been added to the waitlist.", True


def cancel_registration(user: User, event: Event) -> Tuple[bool, str, Optional[Registration]]:
    """
    Cancel a user's registration or waitlist entry before the event starts.
    Automatically promotes the earliest waitlisted user if a confirmed seat opens.
    Returns (success, message, promoted_registration).
    """
    if event.has_started:
        return False, "Cancellation is closed once the event has started.", None

    reg = get_user_registration(user.id, event.id)
    if not reg or reg.status == "cancelled":
        return False, "No active registration found for this event.", None

    if reg.is_checked_in:
        return False, "Cannot cancel after you have already checked in.", None

    was_registered = reg.status == "registered"
    reg.status = "cancelled"
    promoted: Optional[Registration] = None

    if was_registered and event.status == "approved" and not event.has_started:
        active_count = (
            Registration.query.filter(
                Registration.event_id == event.id,
                Registration.status == "registered",
                Registration.id != reg.id,
            ).count()
        )
        if active_count < event.capacity:
            promoted = (
                Registration.query.filter_by(event_id=event.id, status="waitlisted")
                .order_by(Registration.registered_at.asc(), Registration.id.asc())
                .first()
            )
            if promoted:
                promoted.status = "registered"

    db.session.commit()
    if promoted:
        return (
            True,
            f"Registration cancelled. {promoted.user.name} was automatically promoted from the waitlist.",
            promoted,
        )
    return True, "Registration cancelled.", None


def generate_ticket_qr_bytes(ticket_token: str) -> bytes:
    """Generate a high-contrast PNG QR code for a registration ticket token."""
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=10,
        border=3,
    )
    qr.add_data(ticket_token)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#141132", back_color="#FFFFFF")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return buf.getvalue()
