import calendar
from datetime import date, datetime, timedelta
from typing import Dict, List, Optional

from sqlalchemy import or_
from app.models import Event, Registration, User, now_ist


def build_filtered_events_query(
    user: User,
    tab: str = "all",
    search: str = "",
    club_id: Optional[int] = None,
):
    """Build SQLAlchemy query for calendar and event views honoring visibility and tabs."""
    query = Event.query

    # Non-admins/non-owners only see approved or archived events
    if tab == "archived":
        query = query.filter(Event.status == "archived")
    elif tab == "public":
        query = query.filter(Event.status == "approved", Event.visibility == "public")
    elif tab == "my":
        reg_event_ids = (
            Registration.query.with_entities(Registration.event_id)
            .filter(
                Registration.user_id == user.id,
                Registration.status.in_(["registered", "waitlisted"]),
            )
            .subquery()
        )
        query = query.filter(
            or_(
                Event.id.in_(reg_event_ids),
                Event.organizer_id == user.id,
            ),
            Event.status != "rejected",
        )
    else:
        # "all" tab: active approved events; organizers also see own pending, admins see all non-archived
        if user.is_admin:
            query = query.filter(Event.status.in_(["approved", "pending"]))
        elif user.is_organizer:
            query = query.filter(
                or_(
                    Event.status == "approved",
                    (Event.organizer_id == user.id) & (Event.status == "pending"),
                )
            )
        else:
            query = query.filter(Event.status == "approved")

    if club_id:
        query = query.filter(Event.club_id == club_id)

    if search:
        like_term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Event.title.ilike(like_term),
                Event.venue.ilike(like_term),
                Event.category.ilike(like_term),
            )
        )

    return query.order_by(Event.start_at.asc())


def get_month_grid(year: int, month: int, events: List[Event]) -> Dict:
    """
    Build a Monday-first month grid using Python's calendar module.
    Returns weeks of day dicts with date, in_month, is_today, and events.
    """
    cal = calendar.Calendar(firstweekday=0)  # 0 = Monday
    month_days = cal.monthdatescalendar(year, month)
    today = now_ist().date()

    events_by_day: Dict[date, List[Event]] = {}
    for ev in events:
        ev_date = ev.start_at.date()
        events_by_day.setdefault(ev_date, []).append(ev)

    weeks = []
    for week in month_days:
        week_cells = []
        for day_dt in week:
            day_events = events_by_day.get(day_dt, [])
            week_cells.append(
                {
                    "date": day_dt,
                    "iso": day_dt.isoformat(),
                    "day": day_dt.day,
                    "in_month": day_dt.month == month,
                    "is_today": day_dt == today,
                    "events": day_events,
                }
            )
        weeks.append(week_cells)

    first_day = date(year, month, 1)
    last_day = date(year, month, calendar.monthrange(year, month)[1])

    prev_month = (first_day - timedelta(days=1)).replace(day=1)
    next_month = (last_day + timedelta(days=1)).replace(day=1)

    return {
        "weeks": weeks,
        "month_name": first_day.strftime("%B %Y"),
        "range_label": f"{first_day.strftime('%b %d, %Y')} – {last_day.strftime('%b %d, %Y')}",
        "prev_year": prev_month.year,
        "prev_month": prev_month.month,
        "next_year": next_month.year,
        "next_month": next_month.month,
        "today_badge_month": today.strftime("%b").upper(),
        "today_badge_day": today.day,
    }


def get_week_grid(anchor_date: date, events: List[Event]) -> Dict:
    """Build a Monday-Sunday 7-day week view centered on anchor_date."""
    start_of_week = anchor_date - timedelta(days=anchor_date.weekday())
    end_of_week = start_of_week + timedelta(days=6)
    today = now_ist().date()

    events_by_day: Dict[date, List[Event]] = {}
    for ev in events:
        events_by_day.setdefault(ev.start_at.date(), []).append(ev)

    days = []
    for offset in range(7):
        day_dt = start_of_week + timedelta(days=offset)
        days.append(
            {
                "date": day_dt,
                "iso": day_dt.isoformat(),
                "day_name": day_dt.strftime("%a"),
                "day_num": day_dt.day,
                "is_today": day_dt == today,
                "events": events_by_day.get(day_dt, []),
            }
        )

    return {
        "days": days,
        "range_label": f"{start_of_week.strftime('%b %d')} – {end_of_week.strftime('%b %d, %Y')}",
        "prev_date": (start_of_week - timedelta(days=7)).isoformat(),
        "next_date": (start_of_week + timedelta(days=7)).isoformat(),
    }
