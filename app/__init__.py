import os
from datetime import datetime
from flask import Flask, render_template, url_for
from flask_login import current_user

from config import Config
from app.extensions import db, login_manager, csrf, limiter
from app.models import Club, Event, User, CATEGORY_COLORS, now_ist


def create_app(config_class=Config) -> Flask:
    """Application factory for RVCE Events."""
    app = Flask(__name__)
    app.config.from_object(config_class)

    os.makedirs(app.instance_path, exist_ok=True)
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)
    limiter.init_app(app)

    @login_manager.user_loader
    def load_user(user_id: str):
        user = db.session.get(User, int(user_id))
        return user if (user and user.is_active) else None

    # Register blueprints
    from app.blueprints.auth import auth_bp
    from app.blueprints.dashboard import dashboard_bp
    from app.blueprints.events import events_bp
    from app.blueprints.calendar import calendar_bp
    from app.blueprints.checkin import checkin_bp
    from app.blueprints.admin import admin_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(events_bp)
    app.register_blueprint(calendar_bp)
    app.register_blueprint(checkin_bp)
    app.register_blueprint(admin_bp)

    @app.context_processor
    def inject_global_context():
        clubs = Club.query.order_by(Club.name.asc()).all()
        pending_count = 0
        pending_accounts_count = 0
        if current_user.is_authenticated and current_user.is_admin:
            pending_count = Event.query.filter_by(status="pending").count()
            pending_accounts_count = User.query.filter_by(account_status="pending").count()

        campus_dir = os.path.join(app.static_folder, "img", "campus")
        campus_photos = sorted(
            [
                f"img/campus/{fname}"
                for fname in os.listdir(campus_dir)
                if fname.lower().endswith((".png", ".jpg", ".jpeg", ".webp"))
            ]
        ) if os.path.isdir(campus_dir) else []

        def event_cover_url(event):
            if event.cover_path:
                return url_for("static", filename=event.cover_path)
            if campus_photos:
                idx = (event.id or 0) % len(campus_photos)
                return url_for("static", filename=campus_photos[idx])
            return url_for("static", filename=f"img/covers/{event.category.lower()}.png")

        return {
            "sidebar_clubs": clubs,
            "pending_approvals_count": pending_count,
            "pending_accounts_count": pending_accounts_count,
            "category_colors": CATEGORY_COLORS,
            "current_year": now_ist().year,
            "event_cover_url": event_cover_url,
            "campus_photos": campus_photos,
        }

    @app.errorhandler(403)
    def forbidden_error(error):
        return render_template("errors/403.html"), 403

    @app.errorhandler(404)
    def not_found_error(error):
        return render_template("errors/404.html"), 404

    @app.errorhandler(500)
    def internal_error(error):
        db.session.rollback()
        return render_template("errors/500.html"), 500

    with app.app_context():
        db.create_all()

    return app
