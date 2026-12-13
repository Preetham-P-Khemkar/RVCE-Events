from flask import (
    Blueprint,
    Response,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)
from flask_login import current_user

from app.decorators import admin_required
from app.extensions import db
from app.forms import (
    AdminResetPasswordForm,
    AdminUserCreateForm,
    ClubForm,
    make_choices,
)
from app.models import Club, Event, User
from app.services.event_service import (
    approve_event,
    archive_past_events,
    reject_event,
)
from app.services.report_service import (
    export_attendance_csv,
    get_department_registration_stats,
    get_event_attendance_summary,
)

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


@admin_bp.route("/approvals")
@admin_required
def approvals():
    archive_past_events()
    pending_events = (
        Event.query.filter_by(status="pending")
        .order_by(Event.start_at.asc())
        .all()
    )
    recent_reviewed = (
        Event.query.filter(Event.status.in_(["approved", "rejected"]))
        .order_by(Event.start_at.desc())
        .limit(10)
        .all()
    )
    return render_template(
        "admin/approvals.html",
        pending_events=pending_events,
        recent_reviewed=recent_reviewed,
    )


@admin_bp.route("/events/<int:event_id>/approve", methods=["POST"])
@admin_required
def approve_event_route(event_id: int):
    event = db.get_or_404(Event, event_id)
    ok, err = approve_event(event)
    if ok:
        flash(f"Approved '{event.title}'. It is now visible to students.", "success")
    else:
        flash(err, "danger")
    return redirect(request.referrer or url_for("admin.approvals"))


@admin_bp.route("/events/<int:event_id>/reject", methods=["POST"])
@admin_required
def reject_event_route(event_id: int):
    event = db.get_or_404(Event, event_id)
    reject_event(event)
    flash(f"Rejected '{event.title}'.", "info")
    return redirect(request.referrer or url_for("admin.approvals"))


@admin_bp.route("/reports")
@admin_required
def reports():
    archive_past_events()
    summary = get_event_attendance_summary()
    dept_stats = get_department_registration_stats(current_app.config["DEPARTMENTS"])
    return render_template(
        "admin/reports.html",
        summary=summary,
        dept_stats=dept_stats,
    )


@admin_bp.route("/reports/export")
@admin_required
def export_all_csv():
    csv_data = export_attendance_csv()
    return Response(
        csv_data,
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=rvce_events_attendance.csv"},
    )


@admin_bp.route("/reports/export/<int:event_id>")
@admin_required
def export_event_csv(event_id: int):
    event = db.get_or_404(Event, event_id)
    csv_data = export_attendance_csv(event_id=event.id)
    filename = f"rvce_event_{event.id}_attendance.csv"
    return Response(
        csv_data,
        mimetype="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


@admin_bp.route("/users", methods=["GET", "POST"])
@admin_required
def users():
    form = AdminUserCreateForm()
    form.department.choices = make_choices([(d, d) for d in current_app.config["DEPARTMENTS"]])
    reset_form = AdminResetPasswordForm()

    if form.validate_on_submit():
        norm_email = form.email.data.strip().lower()
        norm_usn = form.usn.data.strip().upper() if form.usn.data else None
        if User.query.filter_by(email=norm_email).first():
            flash("A user with this email already exists.", "danger")
        elif norm_usn and User.query.filter_by(usn=norm_usn).first():
            flash("A user with this USN already exists.", "danger")
        else:
            new_user = User(
                name=form.name.data.strip(),
                usn=norm_usn or None,
                email=norm_email,
                role=form.role.data,
                account_status="approved",
                department=form.department.data,
                semester=int(form.semester.data) if form.semester.data else None,
            )
            new_user.set_password(form.password.data)
            db.session.add(new_user)
            db.session.commit()
            flash(f"Created user {new_user.name} ({new_user.role}).", "success")
            return redirect(url_for("admin.users"))

    active_tab = request.args.get("tab", "directory")
    if active_tab not in ("directory", "requests"):
        active_tab = "directory"

    q = (request.args.get("q") or "").strip()
    role_filter = (request.args.get("role") or "").strip()
    query = User.query.filter_by(account_status="approved")
    if role_filter in ("admin", "organizer", "student"):
        query = query.filter_by(role=role_filter)
    if q:
        like_q = f"%{q}%"
        query = query.filter(
            (User.name.ilike(like_q)) | (User.email.ilike(like_q)) | (User.usn.ilike(like_q))
        )

    all_users = query.order_by(User.created_at.desc()).all()
    pending_requests = (
        User.query.filter_by(account_status="pending")
        .order_by(User.created_at.asc())
        .all()
    )
    return render_template(
        "admin/users.html",
        users=all_users,
        pending_requests=pending_requests,
        active_tab=active_tab,
        form=form,
        reset_form=reset_form,
        search_q=q,
        role_filter=role_filter,
    )


@admin_bp.route("/users/<int:user_id>/approve", methods=["POST"])
@admin_required
def approve_account(user_id: int):
    user = db.get_or_404(User, user_id)
    user.account_status = "approved"
    db.session.commit()
    flash(f"Approved account for {user.name} ({user.usn or user.email}).", "success")
    return redirect(url_for("admin.users", tab="requests"))


@admin_bp.route("/users/<int:user_id>/reject", methods=["POST"])
@admin_required
def reject_account(user_id: int):
    user = db.get_or_404(User, user_id)
    if user.account_status != "pending":
        flash("Only pending account requests can be rejected and deleted.", "warning")
        return redirect(url_for("admin.users", tab="requests"))
    label = f"{user.name} ({user.usn or user.email})"
    db.session.delete(user)
    db.session.commit()
    flash(f"Rejected and removed request for {label}. Their USN and email can register again.", "info")
    return redirect(url_for("admin.users", tab="requests"))


@admin_bp.route("/users/requests/approve-all", methods=["POST"])
@admin_required
def approve_all_accounts():
    pending = User.query.filter_by(account_status="pending").all()
    count = len(pending)
    for user in pending:
        user.account_status = "approved"
    db.session.commit()
    if count:
        flash(f"Approved {count} pending student account{'s' if count != 1 else ''}.", "success")
    else:
        flash("No pending account requests to approve.", "info")
    return redirect(url_for("admin.users", tab="requests"))


@admin_bp.route("/users/<int:user_id>/role", methods=["POST"])
@admin_required
def update_user_role(user_id: int):
    user = db.get_or_404(User, user_id)
    new_role = request.form.get("role", "student")
    if new_role not in ("admin", "organizer", "student"):
        flash("Invalid role selected.", "danger")
        return redirect(url_for("admin.users"))
    if user.id == current_user.id and new_role != "admin":
        flash("You cannot remove your own admin role.", "warning")
        return redirect(url_for("admin.users"))

    user.role = new_role
    db.session.commit()
    flash(f"Updated {user.name}'s role to {new_role}.", "success")
    return redirect(url_for("admin.users"))


@admin_bp.route("/users/<int:user_id>/reset-password", methods=["POST"])
@admin_required
def reset_user_password(user_id: int):
    user = db.get_or_404(User, user_id)
    new_pw = (request.form.get("new_password") or "").strip()
    if len(new_pw) < 8:
        flash("New password must be at least 8 characters.", "danger")
        return redirect(url_for("admin.users"))

    user.set_password(new_pw)
    db.session.commit()
    flash(f"Password reset for {user.name}.", "success")
    return redirect(url_for("admin.users"))


@admin_bp.route("/clubs", methods=["GET", "POST"])
@admin_required
def clubs():
    form = ClubForm()
    if form.validate_on_submit():
        name = form.name.data.strip()
        if Club.query.filter_by(name=name).first():
            flash("A club with that name already exists.", "danger")
        else:
            club = Club(
                name=name,
                color=form.color.data.strip(),
                description=(form.description.data or "").strip(),
            )
            db.session.add(club)
            db.session.commit()
            flash(f"Added club '{club.name}'.", "success")
            return redirect(url_for("admin.clubs"))

    all_clubs = Club.query.order_by(Club.name.asc()).all()
    return render_template("admin/clubs.html", clubs=all_clubs, form=form)


@admin_bp.route("/clubs/<int:club_id>/delete", methods=["POST"])
@admin_required
def delete_club(club_id: int):
    club = db.get_or_404(Club, club_id)
    if club.events.count() > 0:
        flash("Cannot delete a club that still has events.", "warning")
        return redirect(url_for("admin.clubs"))
    db.session.delete(club)
    db.session.commit()
    flash(f"Deleted club '{club.name}'.", "info")
    return redirect(url_for("admin.clubs"))
