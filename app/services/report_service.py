import csv
import io
from typing import Dict, List

from sqlalchemy import func
from app.extensions import db
from app.models import Club, Event, Registration, User

_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def sanitize_csv_cell(value) -> str:
    """Prefix spreadsheet formula triggers so exported CSV cells cannot execute formulas."""
    if value is None:
        return ""
    text = str(value)
    if text.startswith(_FORMULA_PREFIXES) or text.lstrip().startswith(("=", "+", "-", "@")):
        return f"'{text}"
    return text


def get_department_registration_stats(departments: List[str]) -> List[Dict]:
    """Return active registration counts grouped by student department, sorted high to low."""
    rows = (
        db.session.query(User.department, func.count(Registration.id))
        .join(Registration, Registration.user_id == User.id)
        .filter(Registration.status == "registered")
        .group_by(User.department)
        .all()
    )
    counts = {dept: count for dept, count in rows}
    total_regs = sum(counts.values()) or 1
    max_val = max(counts.values(), default=1) or 1
    result = []
    for dept in departments:
        val = counts.get(dept, 0)
        result.append(
            {
                "department": dept,
                "count": val,
                "percent": round((val / max_val) * 100) if val else 4,
                "share_pct": round((val / total_regs) * 100, 1) if val else 0.0,
            }
        )
    result.sort(key=lambda item: (-item["count"], item["department"]))
    return result


def get_event_attendance_summary() -> List[Dict]:
    """Compute attendance & capacity metrics across all non-rejected events."""
    events = (
        Event.query.filter(Event.status.in_(["approved", "archived", "pending"]))
        .order_by(Event.start_at.desc())
        .all()
    )
    summary = []
    for ev in events:
        reg_count = ev.registered_count
        checked_in = ev.checked_in_count
        waitlist = ev.waitlist_count
        attendance_rate = round((checked_in / reg_count) * 100) if reg_count else 0
        summary.append(
            {
                "event": ev,
                "registered": reg_count,
                "waitlisted": waitlist,
                "checked_in": checked_in,
                "attendance_rate": attendance_rate,
            }
        )
    return summary


def export_attendance_csv(event_id: int = None) -> str:
    """Generate CSV text for event attendance (single event or all events)."""
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "Event ID",
            "Event Title",
            "Club",
            "Category",
            "Venue",
            "Event Start",
            "Student Name",
            "USN",
            "Email",
            "Department",
            "Semester",
            "Registration Status",
            "Registered At",
            "Checked In At",
        ]
    )

    query = (
        Registration.query.join(Event, Registration.event_id == Event.id)
        .join(User, Registration.user_id == User.id)
        .join(Club, Event.club_id == Club.id)
    )
    if event_id is not None:
        query = query.filter(Event.id == event_id)

    rows = query.order_by(Event.start_at.desc(), Registration.registered_at.asc()).all()
    for reg in rows:
        writer.writerow(
            [
                reg.event.id,
                sanitize_csv_cell(reg.event.title),
                sanitize_csv_cell(reg.event.club.name if reg.event.club else ""),
                sanitize_csv_cell(reg.event.category),
                sanitize_csv_cell(reg.event.venue),
                reg.event.start_at.strftime("%Y-%m-%d %H:%M"),
                sanitize_csv_cell(reg.user.name),
                sanitize_csv_cell(reg.user.usn or ""),
                sanitize_csv_cell(reg.user.email),
                sanitize_csv_cell(reg.user.department),
                reg.user.semester or "",
                sanitize_csv_cell(reg.status),
                reg.registered_at.strftime("%Y-%m-%d %H:%M"),
                reg.checked_in_at.strftime("%Y-%m-%d %H:%M") if reg.checked_in_at else "",
            ]
        )

    return output.getvalue()
