from urllib.parse import urlparse
from flask import (
    Blueprint,
    current_app,
    flash,
    g,
    redirect,
    render_template,
    request,
    url_for,
)
from flask_login import current_user, login_required, login_user, logout_user

from app.extensions import limiter
from app.forms import LoginForm, RegisterForm, make_choices
from app.services.auth_service import (
    authenticate_user,
    get_role_redirect_endpoint,
    register_student,
)

auth_bp = Blueprint("auth", __name__)


def _is_safe_next_url(target: str) -> bool:
    if not target:
        return False
    parsed = urlparse(target)
    return not parsed.netloc and target.startswith("/") and not target.startswith("//")


@auth_bp.route("/login", methods=["GET", "POST"])
@limiter.limit(
    "5 per minute",
    methods=["POST"],
    deduct_when=lambda response: getattr(g, "login_failed", False),
)
def login():
    if current_user.is_authenticated:
        return redirect(url_for(get_role_redirect_endpoint(current_user)))

    form = LoginForm()
    auth_error = None

    if form.validate_on_submit():
        user = authenticate_user(form.identifier.data, form.password.data)
        if user:
            if not user.is_active:
                return render_template("auth/pending.html", pending_user=user), 403
            login_user(user, remember=form.remember_me.data)
            flash(f"Welcome back, {user.name}!", "success")
            next_url = request.args.get("next")
            if _is_safe_next_url(next_url):
                return redirect(next_url)
            return redirect(url_for(get_role_redirect_endpoint(user)))
        g.login_failed = True
        auth_error = "Invalid credentials"
        return render_template("auth/login.html", form=form, auth_error=auth_error), 401

    return render_template("auth/login.html", form=form, auth_error=auth_error)


@auth_bp.errorhandler(429)
def login_rate_limit(error):
    form = LoginForm()
    return (
        render_template(
            "auth/login.html",
            form=form,
            auth_error="Too many failed login attempts. Account temporarily locked for 1 minute.",
        ),
        429,
    )


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.index"))

    form = RegisterForm()
    form.department.choices = make_choices([(d, d) for d in current_app.config["DEPARTMENTS"]])
    reg_error = None
    allowed_domain = current_app.config["ALLOWED_EMAIL_DOMAIN"]

    if form.validate_on_submit():
        user, err = register_student(
            name=form.name.data,
            usn=form.usn.data,
            email=form.email.data,
            department=form.department.data,
            semester=int(form.semester.data),
            password=form.password.data,
        )
        if err:
            reg_error = err
            return render_template(
                "auth/register.html",
                form=form,
                reg_error=reg_error,
                allowed_domain=allowed_domain,
            ), 400

        return render_template("auth/pending.html", pending_user=user)

    return render_template(
        "auth/register.html",
        form=form,
        reg_error=reg_error,
        allowed_domain=allowed_domain,
    )


@auth_bp.route("/logout", methods=["POST"])
@login_required
def logout():
    logout_user()
    flash("You have been signed out.", "info")
    return redirect(url_for("auth.login"))
