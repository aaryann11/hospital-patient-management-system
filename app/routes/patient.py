from flask import Blueprint

bp = Blueprint("patient",__name__)


@bp.route("/")
def dashboard():
    return "Patient dashboard"