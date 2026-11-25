from flask import Blueprint, flash, redirect, render_template, request, url_for
from werkzeug.routing import BuildError

from ..data import repository
from ..security import check_password, login_user, logout_user

bp = Blueprint("auth", __name__)

# Where each role lands after login. Roles without a page yet go to "/".
ROLE_HOME = {
    "admin": "admin.dashboard",
    "doctor": "doctor.dashboard",
    "patient": "patient.dashboard",
}


def _home_for(user):
    endpoint = ROLE_HOME.get(user["role"])
    try:
        return url_for(endpoint) if endpoint else "/"
    except BuildError:
        return "/"


def _safe_next(target):
    """Allow only local paths: starts with / but not // (or /\\), so no off-site redirects."""
    if target and target.startswith("/") and not target.startswith(("//", "/\\")):
        return target
    return None


@bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        user = repository.get_user_by_email(request.form.get("email", ""))
        password = request.form.get("password", "")

        # One message for every failure: don't reveal which emails have accounts
        if (user is None or not user.get("is_active") or user.get("profile_archived") or user.get("profile_unavailable")
                or not check_password(password, user["password_hash"])):
            flash("Invalid email or password.", "danger")
            return render_template("auth/login.html"), 401

        login_user(user)
        return redirect(_safe_next(request.args.get("next")) or _home_for(user))
    return render_template("auth/login.html")


@bp.route("/logout", methods=["POST"])  # POST, so a link on another site can't log you out
def logout():
    logout_user()
    flash("You have been logged out.", "info")
    return redirect(url_for("auth.login"))
