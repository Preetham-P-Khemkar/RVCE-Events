import io
from flask import (
    Blueprint,
    abort,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    send_file,
    url_for,
)
from flask_login import current_user, login_required

from app.decorators import organizer_or_admin_required
from app.extensions import db
from app.models import Event, Registration
from app.services.checkin_service import process_checkin
from app.services.event_service import archive_past_events
from app.services.registration_service import generate_ticket_qr_bytes

checkin_bp = Blueprint("checkin", __name__, url_prefix="/checkin")


@checkin_bp.route("/tickets")
@login_required
def my_tickets():
    archive_past_events()
    highlight_id = request.args.get("highlight", type=int)

    registrations = (
        Registration.query.join(Event, Registration.event_id == Event.id)
        .filter(
            Registration.user_id == current_user.id,
            Registration.status != "cancelled",
        )
        .order_by(Event.start_at.desc())
        .all()
    )

    upcoming_regs = [r for r in registrations if not r.event.is_past]
    past_regs = [r for r in registrations if r.event.is_past]

    return render_template(
        "checkin/tickets.html",
        upcoming_regs=upcoming_regs,
        past_regs=past_regs,
        highlight_id=highlight_id,
    )


@checkin_bp.route("/qr/<token>.png")
@login_required
def ticket_qr(token: str):
    reg = Registration.query.filter_by(ticket_token=token).first_or_404()
    if reg.user_id != current_user.id and not current_user.can_manage_events:
        abort(403)
    png_bytes = generate_ticket_qr_bytes(reg.ticket_token)
    return send_file(io.BytesIO(png_bytes), mimetype="image/png")


@checkin_bp.route("/scanner", methods=["GET", "POST"])
@organizer_or_admin_required
def scanner():
    archive_past_events()
    event_id = request.args.get("event_id", type=int) or request.form.get("event_id", type=int)

    if current_user.is_admin:
        manageable_events = (
            Event.query.filter(Event.status.in_(["approved", "archived"]))
            .order_by(Event.start_at.desc())
            .all()
        )
    else:
        manageable_events = (
            Event.query.filter(
                Event.organizer_id == current_user.id,
                Event.status.in_(["approved", "archived"]),
            )
            .order_by(Event.start_at.desc())
            .all()
        )

    selected_event = None
    if event_id:
        selected_event = db.get_or_404(Event, event_id)
        if not current_user.is_admin and selected_event.organizer_id != current_user.id:
            abort(403)
    elif manageable_events:
        selected_event = manageable_events[0]

    scan_result = None
    if request.method == "POST":
        token = request.form.get("token", "")
        outcome, message, reg = process_checkin(
            token,
            current_user,
            expected_event_id=selected_event.id if selected_event else None,
        )
        scan_result = {
            "outcome": outcome,
            "message": message,
            "attendee": reg.user.name if reg else None,
            "usn": (reg.user.usn or reg.user.email) if reg else None,
            "event_title": reg.event.title if reg else None,
        }

    attendees = []
    if selected_event:
        attendees = (
            Registration.query.filter(
                Registration.event_id == selected_event.id,
                Registration.status.in_(["registered", "waitlisted"]),
            )
            .order_by(Registration.status.asc(), Registration.registered_at.asc())
            .all()
        )

    return render_template(
        "checkin/scanner.html",
        manageable_events=manageable_events,
        selected_event=selected_event,
        attendees=attendees,
        scan_result=scan_result,
    )


@checkin_bp.route("/api/scan", methods=["POST"])
@organizer_or_admin_required
def api_scan():
    payload = request.get_json(silent=True) or {}
    token = payload.get("token", "")
    expected_event_id = payload.get("event_id")

    outcome, message, reg = process_checkin(
        token,
        current_user,
        expected_event_id=int(expected_event_id) if expected_event_id else None,
    )
    status_code = 200 if outcome in ("success", "duplicate") else (403 if outcome == "forbidden" else 400)
    return (
        jsonify(
            {
                "outcome": outcome,
                "message": message,
                "attendee": reg.user.name if reg else None,
                "usn": (reg.user.usn or reg.user.email) if reg else None,
                "department": reg.user.department if reg else None,
                "checked_in_at": (
                    reg.checked_in_at.strftime("%I:%M %p")
                    if reg and reg.checked_in_at
                    else None
                ),
            }
        ),
        status_code,
    )
