from flask import Blueprint

bp = Blueprint("doctor",__name__)


@bp.route("/")
def dashboard():
    return "Doctor dashboard"