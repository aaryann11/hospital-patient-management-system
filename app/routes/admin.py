from flask import Blueprint, render_template
from ..data import repository
from ..security import role_required

bp = Blueprint("admin",__name__)

@bp.before_request
@role_required("admin")
def _require_admin():
    """Runs before EVERY route in this file."""

@bp.route("/")
def dashboard():
    return render_template(
        "admin/dashboard.html",
        department_count=len(repository.list_departments()),
        doctor_count=len(repository.list_doctors()),
        patient_count=len(repository.list_patients()),
    )


@bp.route("/departments")
def departments():
    return render_template(
        "admin/departments.html",
        departments=repository.list_departments(),
    )


@bp.route("/doctors")
def doctors():
    doctors = repository.list_doctors()
    for doctor in doctors:
        department = repository.get_department(doctor["department_id"])
        doctor["department_name"] = department["department_name"] if department else "—"

    return render_template("admin/doctors.html", doctors=doctors)


@bp.route("/patients")
def patients():
    return render_template(
        "admin/patients.html",
        patients=repository.list_patients(),
    )


@bp.route("/users")
def users():
    return render_template(
        "admin/users.html",
        users=repository.list_users(),
    )


@bp.route("/archive")
def archive():
    archived_departments = [
        department
        for department in repository.list_departments(include_archived=True)
        if department["is_archived"]
    ]
    archived_doctors = [
        doctor
        for doctor in repository.list_doctors(include_archived=True)
        if doctor["is_archived"]
    ]
    archived_patients = [
        patient
        for patient in repository.list_patients(include_archived=True)
        if patient["is_archived"]
    ]
    return render_template(
        "admin/archive.html",
        departments=archived_departments,
        doctors=archived_doctors,
        patients=archived_patients,
    )