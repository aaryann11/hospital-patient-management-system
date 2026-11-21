from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for
from ..consultations import MEDICINE_ROWS, can_record, parse_consultation_form
from ..data import repository
from ..security import role_required

bp = Blueprint("doctor",__name__)

@bp.before_request
@role_required("doctor")
def _require_doctor():
    """Runs before EVERY route in this file."""


@bp.route("/")
def dashboard():
    current_user = getattr(g, "user", None)
    doctor_id = current_user.get("doctor_id") if current_user else None
    appointments = (
        repository.list_appointments(doctor_id=doctor_id)
        if doctor_id is not None
        else []
    )

    return render_template(
        "doctor/dashboard.html",
        doctor_name=(current_user.get("display_name") or "Doctor") if current_user else "Doctor",
        has_doctor_profile=doctor_id is not None,
        appointments=appointments,
    )


@bp.route("/appointments")
def appointments():
    current_user = getattr(g, "user", None)
    has_doctor_profile = (
        current_user is not None
        and current_user.get("role") == "doctor"
        and current_user.get("doctor_id") is not None
    )
    doctor_appointments = (
        repository.list_appointments(doctor_id=current_user["doctor_id"])
        if has_doctor_profile
        else []
    )

    return render_template(
        "doctor/appointments.html",
        doctor_name=(current_user.get("display_name") or "Doctor") if has_doctor_profile else "Doctor",
        has_doctor_profile=has_doctor_profile,
        appointments=doctor_appointments,
    )


@bp.route("/appointments/<int:id>/consultation", methods=["GET", "POST"])
def consultation(id):
    current_user = getattr(g, "user", None)
    if not isinstance(current_user, dict) or current_user.get("role") != "doctor":
        abort(403)

    doctor_id = current_user.get("doctor_id")
    if (
        not isinstance(doctor_id, int)
        or isinstance(doctor_id, bool)
        or doctor_id <= 0
        or repository.get_doctor(doctor_id) is None
    ):
        abort(403)

    appointment = repository.get_appointment(id)
    if appointment is None:
        abort(404)
    if appointment["doctor_id"] != doctor_id:
        abort(404)

    consultation_record = repository.get_consultation_for_appointment(id)
    #Prescription Saving logic
    recordable = consultation_record is None and can_record(appointment)
    medicines = repository.list_medicines() if recordable else []
    errors = {}
    if request.method == "POST":
        if not recordable:
            flash("A consultation can't be recorded for this appointment.", "warning")
            return redirect(url_for("doctor.consultation", id=id))
        details, items, errors = parse_consultation_form(
            request.form, {medicine["medicine_id"] for medicine in medicines})
        if not errors:
            try:
                repository.save_consultation(id, details, items)
            except repository.ConsultationExistsError as error:
                flash(str(error), "warning")
            else:
                flash("Consultation saved." + (" Prescription issued." if items else ""), "success")
            return redirect(url_for("doctor.consultation", id=id))

    prescription = None
    if consultation_record and consultation_record.get("consultation_id"):
        prescription = repository.get_prescription_for_consultation(consultation_record["consultation_id"])

    return render_template(
        "doctor/consultation.html",
        doctor_name=current_user.get("display_name") or "Doctor",
        appointment=appointment,
        consultation=consultation_record,
        prescription=prescription,
        can_record=recordable,
        medicines=medicines,
        medicine_rows=MEDICINE_ROWS,
        form=request.form,
        errors=errors,
    ), (400 if errors else 200)


@bp.route("/patients/<int:id>/history")
def patient_history(id):
    current_user = getattr(g, "user", None)
    if not isinstance(current_user, dict) or current_user.get("role") != "doctor":
        abort(403)

    doctor_id = current_user.get("doctor_id")
    if (
        not isinstance(doctor_id, int)
        or isinstance(doctor_id, bool)
        or doctor_id <= 0
        or repository.get_doctor(doctor_id) is None
    ):
        abort(403)

    patient = repository.get_patient(id)
    if patient is None:
        abort(404)

    assigned_appointments = repository.list_appointments(doctor_id=doctor_id)
    if not any(appointment["patient_id"] == id for appointment in assigned_appointments):
        abort(404)

    history = repository.get_patient_history(id)
    return render_template(
        "shared/patient_history.html",
        patient=patient,
        history=history,
    )