from collections import OrderedDict
from datetime import datetime, time, timedelta
from flask import Blueprint, current_app, render_template
from flask_login import current_user, login_required

from app.models import Club, Event, Registration, now_ist
from app.services.event_service import archive_past_events
from app.services.report_service import get_department_registration_stats

dashboard_bp = Blueprint("dashboard", __name__)


def _day_heading(day_date, today_date) -> str:
    if day_date == today_date:
        return "Today"
    if day_date == today_date + timedelta(days=1):
        return "Tomorrow"
    return day_date.strftime("%a, %d %b")


@dashboard_bp.route("/")
@login_required
def index():
    archive_past_events()
    now = now_ist()
    today = now.date()

    # Role-aware Student Dashboard (no admin/department stats exposed)
    if current_user.role == "student":
        my_regs = (
            Registration.query.join(Event, Registration.event_id == Event.id)
            .filter(
                Registration.user_id == current_user.id,
                Registration.status.in_(["registered", "waitlisted"]),
                Event.status == "approved",
                Event.end_at >= now,
            )
            .order_by(Event.start_at.asc())
            .all()
        )

        if my_regs:
            hero_reg = my_regs[0]
            hero_event = hero_reg.event
        else:
            hero_reg = None
            hero_event = (
                Event.query.filter(
                    Event.status == "approved",
                    Event.start_at > now,
                )
                .order_by(Event.start_at.asc())
                .first()
            )
            if not hero_event:
                hero_event = (
                    Event.query.filter(
                        Event.status == "approved",
                        Event.end_at >= now,
                    )
                    .order_by(Event.start_at.asc())
                    .first()
                )

        week_limit = datetime.combine(today + timedelta(days=7), time(23, 59, 59))
        week_events = (
            Event.query.filter(
                Event.status == "approved",
                Event.end_at >= now,
                Event.start_at <= week_limit,
            )
            .order_by(Event.start_at.asc())
            .all()
        )

        grouped = OrderedDict()
        for ev in week_events:
            d = ev.start_at.date()
            if d not in grouped:
                grouped[d] = {
                    "label": _day_heading(d, today),
                    "date_iso": d.isoformat(),
                    "events": [],
                }
            grouped[d]["events"].append(ev)

        clubs = Club.query.order_by(Club.name.asc()).all()
        my_reg_by_event = {r.event_id: r for r in my_regs}

        return render_template(
            "dashboard/student.html",
            hero_event=hero_event,
            hero_reg=hero_reg,
            my_regs=my_regs,
            my_reg_by_event=my_reg_by_event,
            week_groups=list(grouped.values()),
            clubs=clubs,
            now_iso=now.isoformat(timespec="seconds"),
        )

    # Organizer & Admin Dashboard
    upcoming_events = (
        Event.query.filter(Event.status == "approved", Event.end_at >= now)
        .order_by(Event.start_at.asc())
        .all()
    )
    next_events = upcoming_events[:6]

    if current_user.is_admin:
        pending_events = (
            Event.query.filter_by(status="pending")
            .order_by(Event.start_at.asc())
            .all()
        )
    else:
        pending_events = (
            Event.query.filter_by(status="pending", organizer_id=current_user.id)
            .order_by(Event.start_at.asc())
            .all()
        )

    total_capacity = sum(ev.capacity for ev in upcoming_events)
    total_filled = sum(ev.registered_count for ev in upcoming_events)
    seats_pct = round((total_filled / total_capacity) * 100) if total_capacity else 0

    total_checkins = Registration.query.filter(
        Registration.checked_in_at.isnot(None)
    ).count()

    dept_stats = get_department_registration_stats(current_app.config["DEPARTMENTS"])

    return render_template(
        "dashboard/manage.html",
        upcoming_count=len(upcoming_events),
        pending_count=len(pending_events),
        seats_pct=seats_pct,
        total_filled=total_filled,
        total_capacity=total_capacity,
        total_checkins=total_checkins,
        next_events=next_events,
        pending_events=pending_events,
        dept_stats=dept_stats,
    )


@dashboard_bp.route("/design-preview")
def design_preview():
    return render_template("preview.html")
