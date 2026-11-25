from functools import wraps

import bcrypt
from flask import abort, flash, g, redirect, request, session, url_for

from .data import repository


def check_password(plain, password_hash):
    return bcrypt.checkpw(plain.encode(), password_hash.encode())


def load_current_user():
    """Runs before every request (registered in create_app). Sets g.user."""
    user_id = session.get("user_id")
    user = repository.get_user_by_id(user_id) if user_id else None
    g.user = user if user and user.get("is_active") and not user.get("profile_archived") and not user.get("profile_unavailable") else None


def login_user(user):
    session.clear()  # fresh session = no session fixation
    session["user_id"] = user["user_id"]


def logout_user():
    session.clear()


def role_required(*allowed_roles):          # layer 1: receives "admin", "doctor", ...
    def decorator(view):                    # layer 2: receives the route function
        @wraps(view)
        def wrapped(*args, **kwargs):       # layer 3: runs on every request
            if g.get("user") is None:
                flash("Please log in to continue.", "warning")
                return redirect(url_for("auth.login", next=request.path))
            if g.user["role"] not in allowed_roles:
                abort(403)                  # logged in, wrong role
            return view(*args, **kwargs)    # allowed: run the real route
        return wrapped
    return decorator
