from flask import Blueprint
from ..security import role_required

bp = Blueprint("admin",__name__)

@bp.before_request
@role_required("admin")
def _require_admin():
    """Runs before EVERY route in this file."""
    
@bp.route("/")
def dashboard():
    return "Admin dashboard"