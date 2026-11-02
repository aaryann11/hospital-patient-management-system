from flask import Blueprint
from ..security import role_required

bp = Blueprint("patient",__name__)

@bp.before_request
@role_required("patient")
def _require_patient():
    """Runs before EVERY route in this file."""


@bp.route("/")
def dashboard():
    return "Patient dashboard"