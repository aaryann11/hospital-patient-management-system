from flask import Blueprint, abort, g, render_template
from ..data import repository
from ..security import role_required

bp = Blueprint("patient",__name__)

@bp.before_request
@role_required("patient")
def _require_patient():
    """Runs before EVERY route in this file."""


@bp.route("/")
def dashboard():
    current_user = getattr(g, "user", None)
    patient_id = (
        current_user.get("patient_id")
        if isinstance(current_user, dict) and current_user.get("role") == "patient"
        else None
    )
    patient = None
    appointments = []

    if isinstance(patient_id, int) and not isinstance(patient_id, bool) and patient_id > 0:
        patient = repository.get_patient(patient_id)
        if patient is not None and not patient.get("is_archived"):
            appointments = repository.list_appointments(patient_id=patient_id)
        else:
            patient = None

    return render_template(
        "patient/dashboard.html",
        patient=patient,
        appointments=appointments,
    )


@bp.route("/appointments")
def appointments():
    current_user = getattr(g, "user", None)
    patient_id = (
        current_user.get("patient_id")
        if isinstance(current_user, dict) and current_user.get("role") == "patient"
        else None
    )
    patient = None
    patient_appointments = []

    if isinstance(patient_id, int) and not isinstance(patient_id, bool) and patient_id > 0:
        patient = repository.get_patient(patient_id)
        if patient is not None and not patient.get("is_archived"):
            patient_appointments = repository.list_appointments(patient_id=patient_id)
        else:
            patient = None

    return render_template(
        "patient/appointments.html",
        patient=patient,
        appointments=patient_appointments,
    )


@bp.route("/prescriptions")
def prescriptions():
    current_user = getattr(g, "user", None)
    patient_id = (
        current_user.get("patient_id")
        if isinstance(current_user, dict) and current_user.get("role") == "patient"
        else None
    )
    patient = None
    patient_prescriptions = []

    if isinstance(patient_id, int) and not isinstance(patient_id, bool) and patient_id > 0:
        patient = repository.get_patient(patient_id)
        if patient is not None and not patient.get("is_archived"):
            patient_prescriptions = repository.list_prescriptions_for_patient(patient_id)
        else:
            patient = None

    return render_template(
        "patient/prescriptions.html",
        patient=patient,
        prescriptions=patient_prescriptions,
    )


@bp.route("/prescriptions/<int:id>")
def prescription_detail(id):
    current_user = getattr(g, "user", None)
    patient_id = (
        current_user.get("patient_id")
        if isinstance(current_user, dict) and current_user.get("role") == "patient"
        else None
    )
    if not isinstance(patient_id, int) or isinstance(patient_id, bool) or patient_id <= 0:
        abort(404)

    patient = repository.get_patient(patient_id)
    if patient is None or patient.get("is_archived"):
        abort(404)

    prescription = repository.get_prescription(id)
    if prescription is None or prescription.get("patient_id") != patient_id:
        abort(404)

    return render_template(
        "patient/prescription_detail.html",
        prescription=prescription,
    )


@bp.route("/history")
def history():
    current_user = getattr(g, "user", None)
    patient_id = (
        current_user.get("patient_id")
        if isinstance(current_user, dict) and current_user.get("role") == "patient"
        else None
    )
    if not isinstance(patient_id, int) or isinstance(patient_id, bool) or patient_id <= 0:
        abort(404)

    patient = repository.get_patient(patient_id)
    if patient is None or patient.get("is_archived"):
        abort(404)

    patient_history = repository.get_patient_history(patient_id)
    return render_template(
        "shared/patient_history.html",
        patient=patient,
        history=patient_history,
    )