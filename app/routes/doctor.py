from flask import Blueprint
from ..security import role_required

bp = Blueprint("doctor",__name__)

@bp.before_request
@role_required("doctor")
def _require_doctor():
    """Runs before EVERY route in this file."""


@bp.route("/")
def dashboard():
    return "Doctor dashboard"