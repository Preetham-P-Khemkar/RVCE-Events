import os
import uuid
from datetime import datetime, timedelta
from typing import Optional, Tuple

from flask import current_app
from PIL import Image, UnidentifiedImageError
from sqlalchemy import func

from app.extensions import db
from app.models import Event, now_ist


def archive_past_events() -> int:
    """Automatically mark past approved/pending events as archived."""
    now = now_ist()
    stale_events = Event.query.filter(
        Event.end_at < now,
        Event.status.in_(["approved", "pending"]),
    ).all()
    if not stale_events:
        return 0
    for event in stale_events:
        event.status = "archived"
    db.session.commit()
    return len(stale_events)


def validate_event_dates(
    start_at: datetime, end_at: datetime, is_new: bool = True
) -> Optional[str]:
    """Validate event start and end timestamps."""
    if not start_at or not end_at:
        return "Start and end times are required."
    if end_at <= start_at:
        return "End time must be after start time."
    if is_new and start_at < now_ist() - timedelta(minutes=1):
        return "Cannot create an event in the past."
    return None


def find_venue_clash(
    venue: str,
    start_at: datetime,
    end_at: datetime,
    exclude_event_id: Optional[int] = None,
) -> Optional[Event]:
    """Return an overlapping approved event at the same venue, if any."""
    normalized_venue = (venue or "").strip().lower()
    if not normalized_venue:
        return None

    query = Event.query.filter(
        Event.status == "approved",
        func.lower(func.trim(Event.venue)) == normalized_venue,
        Event.start_at < end_at,
        Event.end_at > start_at,
    )
    if exclude_event_id is not None:
        query = query.filter(Event.id != exclude_event_id)
    return query.order_by(Event.start_at.asc()).first()


def save_cover_image(file_storage) -> Tuple[Optional[str], Optional[str]]:
    """Validate and save an uploaded event cover image, returning relative static path."""
    if not file_storage or not file_storage.filename:
        return None, None

    filename = file_storage.filename
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    allowed = current_app.config.get("ALLOWED_IMAGE_EXTENSIONS", {"png", "jpg", "jpeg", "webp"})
    if ext not in allowed:
        return None, "Invalid image format. Allowed: PNG, JPG, JPEG, WEBP."

    # Check actual stream size (max 2 MB)
    file_storage.stream.seek(0, os.SEEK_END)
    size = file_storage.stream.tell()
    file_storage.stream.seek(0)
    max_bytes = current_app.config.get("MAX_CONTENT_LENGTH", 2 * 1024 * 1024)
    if size > max_bytes:
        return None, "Cover image exceeds the 2 MB size limit."

    try:
        image = Image.open(file_storage.stream)
        image.verify()
        file_storage.stream.seek(0)
        image = Image.open(file_storage.stream)
        if image.mode not in ("RGB", "RGBA"):
            image = image.convert("RGB")
    except (UnidentifiedImageError, OSError):
        return None, "Uploaded file is not a valid image."

    upload_dir = current_app.config["UPLOAD_FOLDER"]
    os.makedirs(upload_dir, exist_ok=True)
    safe_name = f"cover_{uuid.uuid4().hex[:12]}.{ext}"
    target_path = os.path.join(upload_dir, safe_name)

    # Resize gently if huge, preserving aspect ratio
    image.thumbnail((1200, 1200))
    image.save(target_path)
    return f"uploads/{safe_name}", None


def create_event(data: dict, organizer, cover_file=None) -> Tuple[Optional[Event], Optional[str]]:
    """Create an event enforcing date rules, venue clash (for admins), and status workflow."""
    date_err = validate_event_dates(data["start_at"], data["end_at"], is_new=True)
    if date_err:
        return None, date_err

    target_status = "approved" if organizer.is_admin else "pending"
    clash = find_venue_clash(data["venue"], data["start_at"], data["end_at"])
    if clash and target_status == "approved":
        return (
            None,
            f"Venue clash: '{clash.title}' is already approved at {clash.venue} "
            f"({clash.start_at.strftime('%d %b %Y, %I:%M %p')} - {clash.end_at.strftime('%I:%M %p')}).",
        )

    cover_path = None
    if cover_file and cover_file.filename:
        cover_path, img_err = save_cover_image(cover_file)
        if img_err:
            return None, img_err

    event = Event(
        title=data["title"].strip(),
        description=data["description"].strip(),
        category=data["category"],
        club_id=data["club_id"],
        organizer_id=organizer.id,
        venue=data["venue"].strip(),
        lat=data.get("lat") or current_app.config["CAMPUS_LAT"],
        lng=data.get("lng") or current_app.config["CAMPUS_LNG"],
        start_at=data["start_at"],
        end_at=data["end_at"],
        capacity=data["capacity"],
        visibility=data["visibility"],
        status=target_status,
        cover_path=cover_path,
    )
    db.session.add(event)
    db.session.commit()
    return event, None


def update_event(event: Event, data: dict, actor, cover_file=None) -> Tuple[Optional[Event], Optional[str]]:
    """Update an existing event, checking date rules and venue clashes."""
    date_err = validate_event_dates(data["start_at"], data["end_at"], is_new=False)
    if date_err:
        return None, date_err

    if event.status == "approved":
        clash = find_venue_clash(
            data["venue"], data["start_at"], data["end_at"], exclude_event_id=event.id
        )
        if clash:
            return (
                None,
                f"Venue clash: '{clash.title}' is already approved at {clash.venue} "
                f"({clash.start_at.strftime('%d %b %Y, %I:%M %p')} - {clash.end_at.strftime('%I:%M %p')}).",
            )

    if cover_file and cover_file.filename:
        cover_path, img_err = save_cover_image(cover_file)
        if img_err:
            return None, img_err
        event.cover_path = cover_path

    event.title = data["title"].strip()
    event.description = data["description"].strip()
    event.category = data["category"]
    event.club_id = data["club_id"]
    event.venue = data["venue"].strip()
    event.lat = data.get("lat") or event.lat
    event.lng = data.get("lng") or event.lng
    event.start_at = data["start_at"]
    event.end_at = data["end_at"]
    event.capacity = data["capacity"]
    event.visibility = data["visibility"]

    # If an organizer edits a rejected event, reset to pending for re-review
    if not actor.is_admin and event.status == "rejected":
        event.status = "pending"

    db.session.commit()
    return event, None


def approve_event(event: Event) -> Tuple[bool, Optional[str]]:
    """Approve a pending event after verifying there is no venue clash."""
    if event.end_at < now_ist():
        event.status = "archived"
        db.session.commit()
        return False, "Event has already ended and was moved to Archived."

    clash = find_venue_clash(
        event.venue, event.start_at, event.end_at, exclude_event_id=event.id
    )
    if clash:
        return (
            False,
            f"Cannot approve due to venue clash with '{clash.title}' at {clash.venue} "
            f"({clash.start_at.strftime('%d %b %Y, %I:%M %p')} - {clash.end_at.strftime('%I:%M %p')}).",
        )

    event.status = "approved"
    db.session.commit()
    return True, None


def get_cover_tint_rgb(static_folder: str, event: Event) -> str:
    """Sample a rich ambient RGB tint string ('r, g, b') from an event's cover image."""
    rel_path = event.cover_path
    if not rel_path:
        campus_dir = os.path.join(static_folder, "img", "campus")
        if os.path.isdir(campus_dir):
            photos = sorted(
                f for f in os.listdir(campus_dir)
                if f.lower().endswith((".png", ".jpg", ".jpeg", ".webp"))
            )
            if photos:
                rel_path = os.path.join("img", "campus", photos[(event.id or 0) % len(photos)])
    if not rel_path:
        rel_path = os.path.join("img", "covers", f"{event.category.lower()}.png")

    full_path = os.path.join(static_folder, rel_path)
    try:
        with Image.open(full_path) as im:
            small = im.convert("RGB").resize((24, 24))
            best_rgb = None
            best_score = -1.0
            for r, g, b in small.getdata():
                mx, mn = max(r, g, b), min(r, g, b)
                sat = (mx - mn) / 255.0
                lum = (0.299 * r + 0.587 * g + 0.114 * b) / 255.0
                # Prefer saturated mid-tone pixels so tint is rich without washing out white text
                score = sat * 2.0 + (1.0 - abs(lum - 0.45))
                if score > best_score and lum > 0.12:
                    best_score = score
                    best_rgb = (r, g, b)
            if best_rgb:
                return f"{best_rgb[0]}, {best_rgb[1]}, {best_rgb[2]}"
    except OSError:
        pass

    hex_c = (event.category_color or "#3B82F6").lstrip("#")
    if len(hex_c) == 6:
        return f"{int(hex_c[0:2], 16)}, {int(hex_c[2:4], 16)}, {int(hex_c[4:6], 16)}"
    return "59, 130, 246"


def reject_event(event: Event) -> None:
    """Reject a pending event."""
    event.status = "rejected"
    db.session.commit()
