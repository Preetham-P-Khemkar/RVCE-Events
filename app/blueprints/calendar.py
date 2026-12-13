from datetime import datetime
from flask import Blueprint, render_template, request
from flask_login import current_user, login_required

from app.models import now_ist
from app.services.calendar_service import (
    build_filtered_events_query,
    get_month_grid,
    get_week_grid,
)
from app.services.event_service import archive_past_events

calendar_bp = Blueprint("calendar", __name__, url_prefix="/calendar")


@calendar_bp.route("/")
@login_required
def index():
    archive_past_events()
    today = now_ist().date()

    tab = request.args.get("tab", "all")
    if tab not in ("all", "my", "public", "archived"):
        tab = "all"

    view = request.args.get("view", "month")
    if view not in ("month", "week", "list"):
        view = "month"

    cal_dir = request.args.get("dir", "")
    if cal_dir not in ("prev", "next"):
        cal_dir = ""

    search = (request.args.get("q") or "").strip()
    club_id = request.args.get("club_id", type=int)

    year = request.args.get("year", type=int) or today.year
    month = request.args.get("month", type=int) or today.month
    if month < 1 or month > 12:
        month = today.month

    anchor_str = request.args.get("date")
    try:
        anchor_date = datetime.strptime(anchor_str, "%Y-%m-%d").date() if anchor_str else today
    except ValueError:
        anchor_date = today

    events = build_filtered_events_query(
        user=current_user,
        tab=tab,
        search=search,
        club_id=club_id,
    ).all()

    month_data = get_month_grid(year, month, events)
    week_data = get_week_grid(anchor_date, events)

    # Serialize day events JSON for desktop popover & mobile day agenda
    day_events_map = {}
    for week in month_data["weeks"]:
        for cell in week:
            day_events_map[cell["iso"]] = [
                {
                    "id": ev.id,
                    "title": ev.title,
                    "time": ev.start_at.strftime("%I:%M %p").lstrip("0"),
                    "venue": ev.venue,
                    "category": ev.category,
                    "color": ev.category_color,
                    "url": f"/events/{ev.id}",
                }
                for ev in cell["events"]
            ]

    return render_template(
        "calendar/index.html",
        tab=tab,
        view=view,
        cal_dir=cal_dir,
        search=search,
        year=year,
        month=month,
        today=today,
        month_data=month_data,
        week_data=week_data,
        events=events,
        day_events_map=day_events_map,
    )
