from flask import Blueprint, abort, g, render_template

from ..data import repository
from ..security import role_required

bp = Blueprint("nurse", __name__)


@bp.before_request
@role_required("nurse")
def _require_nurse():
    """Require a signed-in nurse for every route in this blueprint."""


@bp.route("/")
def dashboard():
    nurse = g.user
    return render_template(
        "nurse/dashboard.html",
        nurse_name=nurse.get("display_name") or "Nurse",
        patient_count=len(repository.list_patients()),
        appointment_count=len(repository.list_appointments()),
    )


@bp.route("/patients")
def patients():
    return render_template(
        "nurse/patients.html",
        patients=repository.list_patients(),
    )


@bp.route("/appointments")
def appointments():
    """Prototype-wide list; production access must follow department/care-team policy."""
    return render_template(
        "nurse/appointments.html",
        appointments=repository.list_appointments(),
    )


@bp.route("/appointments/book")
def book_appointment():
    patients = repository.list_patients()
    doctors = repository.list_doctors()
    for doctor in doctors:
        department = repository.get_department(doctor["department_id"])
        doctor["department_name"] = department["department_name"] if department else None

    return render_template(
        "nurse/book_appointment.html",
        patients=patients,
        doctors=doctors,
    )


@bp.route("/patients/<int:id>/history")
def patient_history(id):
    """Prototype-only access; production must enforce approved care-team authorization."""
    patient = repository.get_patient(id)
    if patient is None or patient.get("is_archived"):
        abort(404)

    history = repository.get_patient_history(id)
    return render_template(
        "shared/patient_history.html",
        patient=patient,
        history=history,
    )