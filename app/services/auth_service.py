from typing import Optional, Tuple
from sqlalchemy import or_

from app.extensions import db
from app.models import User


def authenticate_user(identifier: str, password: str) -> Optional[User]:
    """Authenticate a user by email or USN (case-insensitive)."""
    cleaned = (identifier or "").strip()
    if not cleaned or not password:
        return None

    user = User.query.filter(
        or_(
            User.email == cleaned.lower(),
            User.usn == cleaned.upper(),
        )
    ).first()

    if user and user.check_password(password):
        return user
    return None


def register_student(
    name: str,
    usn: str,
    email: str,
    department: str,
    semester: int,
    password: str,
) -> Tuple[Optional[User], Optional[str]]:
    """Create a new student account after checking email and USN uniqueness."""
    norm_email = email.strip().lower()
    norm_usn = usn.strip().upper()

    if User.query.filter_by(email=norm_email).first():
        return None, "An account with this email already exists."
    if User.query.filter_by(usn=norm_usn).first():
        return None, "An account with this USN already exists."

    user = User(
        name=name.strip(),
        usn=norm_usn,
        email=norm_email,
        role="student",
        account_status="pending",
        department=department,
        semester=int(semester),
    )
    user.set_password(password)
    db.session.add(user)
    db.session.commit()
    return user, None


def get_role_redirect_endpoint(user: User) -> str:
    """Determine landing page endpoint after login based on user role."""
    if user.role in ("admin", "organizer"):
        return "dashboard.index"
    return "dashboard.index"
