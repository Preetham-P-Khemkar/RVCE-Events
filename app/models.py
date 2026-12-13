from datetime import datetime
from zoneinfo import ZoneInfo
import secrets
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

from app.extensions import db

IST = ZoneInfo("Asia/Kolkata")


def now_ist() -> datetime:
    """Return current Asia/Kolkata wall-clock time (naive for SQLite comparisons)."""
    return datetime.now(IST).replace(tzinfo=None)


AVATAR_COLORS = [
    "#3730A3",
    "#075985",
    "#065F46",
    "#9A3412",
    "#9D174D",
    "#5B21B6",
    "#991B1B",
    "#115E59",
]

CATEGORY_COLORS = {
    "Technical": "#3B82F6",
    "Cultural": "#EC4899",
    "Sports": "#10B981",
    "Workshop": "#8B5CF6",
    "Seminar": "#F59E0B",
    "Placement": "#06B6D4",
}


class User(UserMixin, db.Model):
    """Application user supporting Admin, Organizer, and Student roles."""

    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    usn = db.Column(db.String(20), unique=True, nullable=True, index=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="student")
    account_status = db.Column(db.String(20), nullable=False, default="approved")
    department = db.Column(db.String(50), nullable=False, default="CSE")
    semester = db.Column(db.Integer, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=now_ist)

    organized_events = db.relationship(
        "Event", back_populates="organizer", lazy="dynamic"
    )
    registrations = db.relationship(
        "Registration", back_populates="user", lazy="dynamic", cascade="all, delete-orphan"
    )

    def set_password(self, password: str) -> None:
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)

    @property
    def initials(self) -> str:
        parts = [p for p in self.name.strip().split() if p]
        if not parts:
            return "RV"
        if len(parts) == 1:
            return parts[0][:2].upper()
        return (parts[0][0] + parts[-1][0]).upper()

    @property
    def avatar_color(self) -> str:
        return AVATAR_COLORS[self.id % len(AVATAR_COLORS)] if self.id else AVATAR_COLORS[0]

    @property
    def is_active(self) -> bool:
        return self.account_status == "approved"

    @property
    def is_admin(self) -> bool:
        return self.role == "admin"

    @property
    def is_organizer(self) -> bool:
        return self.role == "organizer"

    @property
    def can_manage_events(self) -> bool:
        return self.role in ("admin", "organizer")

    def __repr__(self) -> str:
        return f"<User {self.email} ({self.role})>"


class Club(db.Model):
    """Student club or campus organization hosting events."""

    __tablename__ = "clubs"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    color = db.Column(db.String(20), nullable=False, default="#6366F1")
    description = db.Column(db.Text, nullable=False, default="")

    events = db.relationship("Event", back_populates="club", lazy="dynamic")

    def __repr__(self) -> str:
        return f"<Club {self.name}>"


class Event(db.Model):
    """Campus event with schedule, venue, capacity, and approval workflow."""

    __tablename__ = "events"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(160), nullable=False)
    description = db.Column(db.Text, nullable=False)
    category = db.Column(db.String(40), nullable=False, default="Technical")
    club_id = db.Column(db.Integer, db.ForeignKey("clubs.id"), nullable=False)
    organizer_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    venue = db.Column(db.String(160), nullable=False)
    lat = db.Column(db.Float, nullable=False, default=12.9237)
    lng = db.Column(db.Float, nullable=False, default=77.4987)
    start_at = db.Column(db.DateTime, nullable=False, index=True)
    end_at = db.Column(db.DateTime, nullable=False, index=True)
    capacity = db.Column(db.Integer, nullable=False, default=50)
    visibility = db.Column(db.String(20), nullable=False, default="public")
    status = db.Column(db.String(20), nullable=False, default="pending", index=True)
    cover_path = db.Column(db.String(255), nullable=True)

    club = db.relationship("Club", back_populates="events")
    organizer = db.relationship("User", back_populates="organized_events")
    registrations = db.relationship(
        "Registration", back_populates="event", lazy="dynamic", cascade="all, delete-orphan"
    )

    @property
    def category_color(self) -> str:
        return CATEGORY_COLORS.get(self.category, "#3B82F6")

    @property
    def active_registrations(self):
        return self.registrations.filter_by(status="registered").order_by(
            Registration.registered_at.asc()
        )

    @property
    def registered_count(self) -> int:
        return self.registrations.filter_by(status="registered").count()

    @property
    def waitlist_count(self) -> int:
        return self.registrations.filter_by(status="waitlisted").count()

    @property
    def checked_in_count(self) -> int:
        return self.registrations.filter(
            Registration.status == "registered",
            Registration.checked_in_at.isnot(None),
        ).count()

    @property
    def seats_remaining(self) -> int:
        return max(0, self.capacity - self.registered_count)

    @property
    def is_full(self) -> bool:
        return self.registered_count >= self.capacity

    @property
    def has_started(self) -> bool:
        return now_ist() >= self.start_at

    @property
    def is_past(self) -> bool:
        return self.end_at < now_ist()

    @property
    def is_ongoing(self) -> bool:
        now = now_ist()
        return self.status == "approved" and self.start_at <= now <= self.end_at

    @property
    def is_registration_open(self) -> bool:
        return self.status == "approved" and not self.has_started

    def __repr__(self) -> str:
        return f"<Event {self.title} ({self.status})>"


class Registration(db.Model):
    """Student registration / waitlist entry with unique QR ticket token."""

    __tablename__ = "registrations"
    __table_args__ = (
        db.UniqueConstraint("user_id", "event_id", name="uq_user_event_registration"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    event_id = db.Column(db.Integer, db.ForeignKey("events.id"), nullable=False)
    status = db.Column(db.String(20), nullable=False, default="registered", index=True)
    ticket_token = db.Column(
        db.String(64),
        unique=True,
        nullable=False,
        index=True,
        default=lambda: secrets.token_urlsafe(24),
    )
    registered_at = db.Column(db.DateTime, nullable=False, default=now_ist)
    checked_in_at = db.Column(db.DateTime, nullable=True)

    user = db.relationship("User", back_populates="registrations")
    event = db.relationship("Event", back_populates="registrations")

    @property
    def is_checked_in(self) -> bool:
        return self.checked_in_at is not None

    def __repr__(self) -> str:
        return f"<Registration user={self.user_id} event={self.event_id} status={self.status}>"
