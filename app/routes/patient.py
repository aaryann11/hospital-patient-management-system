from datetime import date
from flask import Blueprint, abort,flash, g, redirect, render_template, request, url_for
from ..data import repository
from ..security import role_required
from ..booking import SLOT_TIMES, parse_booking_form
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
        today=date.today(),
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

# --- Booking (Senuri) ------------------------------------------------------
 
@bp.route("/appointments/new", methods=["GET", "POST"])
def book_appointment():
    patient_id = g.user["patient_id"]  # always the logged-in patient, never from the form
    errors = {}
 
    if request.method == "POST":
        booking, errors = parse_booking_form(request.form, patient_id)
        if booking:
            try:
                repository.create_appointment(
                    **booking, booked_by_user_id=g.user["user_id"])
            except repository.SlotTakenError as error:
                errors["time"] = str(error)
            else:
                flash("Appointment booked.", "success")
                return redirect(url_for("patient.appointments"))
 
    page = render_template(
        "shared/book_appointment.html",
        patients=None,  # patients don't choose a patient
        doctors=repository.list_doctors(),
        slot_times=SLOT_TIMES,
        form=request.form,
        errors=errors,
        min_date=date.today().isoformat(),
        back_url=url_for("patient.appointments"),
    )
    return page, (400 if errors else 200)
 
 
@bp.route("/appointments/<int:appointment_id>/cancel", methods=["POST"])
def cancel_appointment(appointment_id):
    appointment = repository.get_appointment(appointment_id)
    # Someone else's appointment looks exactly like one that doesn't exist.
    if appointment is None or appointment["patient_id"] != g.user["patient_id"]:
        abort(404)
 
    if repository.cancel_appointment(appointment_id, "Cancelled by patient"):
        flash("Appointment cancelled.", "success")
    else:
        flash("That appointment can no longer be cancelled.", "warning")
    return redirect(url_for("patient.appointments"))
