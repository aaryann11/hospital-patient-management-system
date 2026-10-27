from flask import Blueprint
#blueprint

bp = Blueprint("public", __name__)

@bp.route("/")
def index():
    return "Home page"


@bp.route("/about")
def about():
    return "About page"


@bp.route("/departments")
def departments():
    return "Departments page"


@bp.route("/doctors")
def doctors():
    return "Doctors page"


@bp.route("/contact")
def contact():
    return "Contacts Page"