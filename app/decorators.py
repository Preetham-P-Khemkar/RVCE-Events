from functools import wraps
from flask import abort
from flask_login import current_user, login_required


def role_required(*roles: str):
    """Restrict access to users possessing one of the specified roles."""

    def decorator(view_func):
        @wraps(view_func)
        @login_required
        def wrapped(*args, **kwargs):
            if current_user.role not in roles:
                abort(403)
            return view_func(*args, **kwargs)

        return wrapped

    return decorator


def admin_required(view_func):
    """Restrict access to Admin users."""
    return role_required("admin")(view_func)


def organizer_or_admin_required(view_func):
    """Restrict access to Organizer and Admin users."""
    return role_required("admin", "organizer")(view_func)
