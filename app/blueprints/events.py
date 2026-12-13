from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    url_for,
)
from flask_login import current_user, login_required
from sqlalchemy import or_

from app.decorators import organizer_or_admin_required
from app.extensions import db
from app.forms import EventForm, make_choices
from app.models import Club, Event, Registration, now_ist
from app.services.event_service import (
    archive_past_events,
    create_event,
    get_cover_tint_rgb,
    update_event,
)
from app.services.registration_service import (
    cancel_registration,
    get_user_registration,
    register_for_event,
)

events_bp = Blueprint("events", __name__, url_prefix="/events")


def _populate_event_form_choices(form: EventForm):
    form.category.choices = make_choices([(c, c) for c in current_app.config["CATEGORIES"]])
    form.club_id.choices = make_choices([
        (club.id, club.name) for club in Club.query.order_by(Club.name.asc()).all()
    ])


def _can_view_event(event: Event) -> bool:
    if event.status in ("approved", "archived"):
        return True
    if current_user.is_authenticated and (
        current_user.is_admin or event.organizer_id == current_user.id
    ):
        return True
    return False


@events_bp.route("/")
@login_required
def list_events():
    archive_past_events()
    q = (request.args.get("q") or "").strip()
    category = (request.args.get("category") or "").strip()
    club_id = request.args.get("club_id", type=int)
    tab = (request.args.get("tab") or "upcoming").strip()

    query = Event.query
    if tab == "archived":
        query = query.filter(Event.status == "archived")
    elif tab == "mine":
        if current_user.can_manage_events:
            query = query.filter(Event.organizer_id == current_user.id)
        else:
            reg_ids = (
                Registration.query.with_entities(Registration.event_id)
                .filter(
                    Registration.user_id == current_user.id,
                    Registration.status.in_(["registered", "waitlisted"]),
                )
                .subquery()
            )
            query = query.filter(Event.id.in_(reg_ids))
    elif tab == "pending" and current_user.can_manage_events:
        if current_user.is_admin:
            query = query.filter(Event.status == "pending")
        else:
            query = query.filter(
                Event.organizer_id == current_user.id, Event.status == "pending"
            )
    else:
        tab = "upcoming"
        if current_user.is_admin:
            query = query.filter(Event.status.in_(["approved", "pending"]))
        elif current_user.is_organizer:
            query = query.filter(
                or_(
                    Event.status == "approved",
                    (Event.organizer_id == current_user.id) & (Event.status == "pending"),
                )
            )
        else:
            query = query.filter(Event.status == "approved")

    if club_id:
        query = query.filter(Event.club_id == club_id)
    if category:
        query = query.filter(Event.category == category)
    if q:
        like_q = f"%{q}%"
        query = query.filter(
            or_(
                Event.title.ilike(like_q),
                Event.venue.ilike(like_q),
                Event.description.ilike(like_q),
            )
        )

    events = query.order_by(Event.start_at.asc()).all()
    clubs = Club.query.order_by(Club.name.asc()).all()
    selected_club = db.session.get(Club, club_id) if club_id else None

    return render_template(
        "events/list.html",
        events=events,
        clubs=clubs,
        categories=current_app.config["CATEGORIES"],
        selected_club=selected_club,
        selected_category=category,
        search_q=q,
        active_tab=tab,
    )


@events_bp.route("/api/search")
@login_required
def api_search():
    archive_past_events()
    q = (request.args.get("q") or "").strip()
    category = (request.args.get("category") or "").strip()

    query = Event.query.filter(Event.status.in_(["approved", "archived"]))
    if category and category != "All":
        query = query.filter(Event.category == category)

    if q:
        like_q = f"%{q}%"
        query = query.filter(
            or_(
                Event.title.ilike(like_q),
                Event.venue.ilike(like_q),
                Event.category.ilike(like_q),
            )
        )
        events = query.order_by(Event.start_at.asc()).limit(8).all()
    else:
        # Before typing: return next 3 upcoming approved events
        events = (
            query.filter(Event.status == "approved")
            .order_by(Event.start_at.asc())
            .limit(3)
            .all()
        )

    results = []
    for ev in events:
        remaining = ev.seats_remaining
        cap = ev.capacity if ev.capacity > 0 else 1
        pct = round((ev.registered_count / cap) * 100)
        if remaining == 0:
            seats_label, seats_variant = "Full · Join waitlist", "full"
        elif pct >= 80:
            seats_label, seats_variant = f"Only {remaining} left", "low"
        else:
            seats_label, seats_variant = f"{remaining} seats left", "open"

        cover = (
            url_for("static", filename=ev.cover_path)
            if ev.cover_path
            else url_for("static", filename=f"img/covers/{ev.category.lower()}.png")
        )
        results.append(
            {
                "id": ev.id,
                "title": ev.title,
                "venue": ev.venue,
                "category": ev.category,
                "category_color": ev.category_color,
                "date": ev.start_at.strftime("%d %b %Y, %I:%M %p"),
                "cover_url": cover,
                "seats_label": seats_label,
                "seats_variant": seats_variant,
                "seats_tooltip": f"{ev.registered_count} of {ev.capacity} registered",
                "url": url_for("events.detail", event_id=ev.id),
            }
        )

    return jsonify({"results": results})


@events_bp.route("/new", methods=["GET", "POST"])
@organizer_or_admin_required
def create():
    form = EventForm()
    _populate_event_form_choices(form)
    if request.method == "GET":
        form.lat.data = current_app.config["CAMPUS_LAT"]
        form.lng.data = current_app.config["CAMPUS_LNG"]

    error_msg = None
    if form.validate_on_submit():
        data = {
            "title": form.title.data,
            "description": form.description.data,
            "category": form.category.data,
            "club_id": form.club_id.data,
            "venue": form.venue.data,
            "lat": form.lat.data,
            "lng": form.lng.data,
            "start_at": form.start_at.data,
            "end_at": form.end_at.data,
            "capacity": form.capacity.data,
            "visibility": form.visibility.data,
        }
        event, error_msg = create_event(data, current_user, form.cover.data)
        if event:
            if event.status == "approved":
                flash(f"Event '{event.title}' published!", "success")
            else:
                flash(
                    f"Event '{event.title}' submitted for Admin approval.",
                    "info",
                )
            return redirect(url_for("events.detail", event_id=event.id))

    return render_template(
        "events/form.html",
        form=form,
        is_edit=False,
        error_msg=error_msg,
        campus_lat=current_app.config["CAMPUS_LAT"],
        campus_lng=current_app.config["CAMPUS_LNG"],
        now_ist_str=now_ist().strftime("%Y-%m-%dT%H:%M"),
    )


@events_bp.route("/<int:event_id>")
@login_required
def detail(event_id: int):
    archive_past_events()
    event = db.get_or_404(Event, event_id)
    if not _can_view_event(event):
        abort(403)

    user_reg = get_user_registration(current_user.id, event.id)
    attendees = [r.user for r in event.active_registrations.limit(6).all()]
    cover_url = (
        url_for("static", filename=event.cover_path)
        if event.cover_path
        else url_for("static", filename=f"img/covers/{event.category.lower()}.png")
    )

    waitlist_position = None
    if user_reg and user_reg.status == "waitlisted":
        waitlist_position = (
            Registration.query.filter(
                Registration.event_id == event.id,
                Registration.status == "waitlisted",
                Registration.registered_at <= user_reg.registered_at,
            ).count()
        )

    cover_tint_rgb = get_cover_tint_rgb(current_app.static_folder, event)

    return render_template(
        "events/detail.html",
        event=event,
        user_reg=user_reg,
        attendees=attendees,
        cover_url=cover_url,
        cover_tint_rgb=cover_tint_rgb,
        waitlist_position=waitlist_position,
    )


@events_bp.route("/<int:event_id>/edit", methods=["GET", "POST"])
@organizer_or_admin_required
def edit(event_id: int):
    event = db.get_or_404(Event, event_id)
    if not current_user.is_admin and event.organizer_id != current_user.id:
        abort(403)

    form = EventForm(obj=event)
    _populate_event_form_choices(form)

    error_msg = None
    if form.validate_on_submit():
        data = {
            "title": form.title.data,
            "description": form.description.data,
            "category": form.category.data,
            "club_id": form.club_id.data,
            "venue": form.venue.data,
            "lat": form.lat.data,
            "lng": form.lng.data,
            "start_at": form.start_at.data,
            "end_at": form.end_at.data,
            "capacity": form.capacity.data,
            "visibility": form.visibility.data,
        }
        updated, error_msg = update_event(event, data, current_user, form.cover.data)
        if updated:
            flash(f"Event '{updated.title}' updated.", "success")
            return redirect(url_for("events.detail", event_id=updated.id))

    return render_template(
        "events/form.html",
        form=form,
        event=event,
        is_edit=True,
        error_msg=error_msg,
        campus_lat=event.lat,
        campus_lng=event.lng,
        now_ist_str=now_ist().strftime("%Y-%m-%dT%H:%M"),
    )


@events_bp.route("/<int:event_id>/register", methods=["POST"])
@login_required
def register(event_id: int):
    archive_past_events()
    event = db.get_or_404(Event, event_id)
    _, message, ok = register_for_event(current_user, event)
    flash(message, "success" if ok else "warning")
    return redirect(url_for("events.detail", event_id=event.id))


@events_bp.route("/<int:event_id>/cancel", methods=["POST"])
@login_required
def cancel(event_id: int):
    event = db.get_or_404(Event, event_id)
    ok, message, _ = cancel_registration(current_user, event)
    flash(message, "info" if ok else "warning")
    return redirect(url_for("events.detail", event_id=event.id))
