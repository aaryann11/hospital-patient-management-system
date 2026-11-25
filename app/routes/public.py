from flask import Blueprint
from flask import render_template
from flask import flash, request, redirect, url_for
#blueprint

bp = Blueprint("public", __name__)

@bp.route("/")
def index():
    return render_template("public/index.html")


@bp.route("/about")
def about():
    return render_template("public/about.html")


@bp.route("/departments")
def departments():
    return render_template("public/departments.html")


@bp.route("/doctors")
def doctors():
    return render_template("public/doctors.html")


@bp.route("/contact", methods=["GET","POST"])
def contact():
    if request.method == "POST":
        flash("Demo submission received. No message was sent or saved.", "info")
        return redirect(url_for("public.contact"))
    return render_template("public/contact.html")

