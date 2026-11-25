from datetime import date

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for
from ..admin_forms import validate_department, validate_doctor, validate_patient
from ..data import repository
from ..security import role_required
from ..booking import SLOT_TIMES, parse_booking_form
from ..accounts import validate_account

bp = Blueprint("admin",__name__)


def _form_values(record=None):
    values = dict(record or {})
    if request.method == "POST":
        values.update(request.form.to_dict())
        if "department_id" in request.form:
            try:
                values["department_id"] = int(request.form["department_id"])
            except ValueError:
                values["department_id"] = request.form["department_id"]
    return values


def _date_value(value):
    return value.isoformat() if hasattr(value, "isoformat") else (value or "")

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


@bp.route("/departments/new", methods=["GET", "POST"])
def department_new():
    errors = {}
    if request.method == "POST":
        data, errors = validate_department(request.form)
        if data is not None:
            try:
                saved_id = repository.create_department(data)
            except repository.DuplicateValueError as error:
                errors[error.field] = error.message
            else:
                if saved_id is None:
                    abort(409)
                flash("Department created.", "success")
                return redirect(url_for("admin.departments"))
    return render_template("admin/department_form.html", department=_form_values(), mode="create", errors=errors), (400 if errors else 200)


@bp.route("/departments/<int:id>/edit", methods=["GET", "POST"])
def department_edit(id):
    department = repository.get_department(id)
    if department is None or department.get("is_archived"):
        abort(404)

    errors = {}
    if request.method == "POST":
        data, errors = validate_department(request.form)
        if data is not None:
            try:
                saved_id = repository.update_department(id, data)
            except repository.DuplicateValueError as error:
                errors[error.field] = error.message
            else:
                if saved_id is None:
                    abort(404)
                flash("Department saved.", "success")
                return redirect(url_for("admin.departments"))
    return render_template("admin/department_form.html", department=_form_values(department), mode="edit", errors=errors), (400 if errors else 200)


@bp.route("/doctors")
def doctors():
    doctors = repository.list_doctors()
    for doctor in doctors:
        department = repository.get_department(doctor["department_id"])
        doctor["department_name"] = department["department_name"] if department else "—"

    return render_template("admin/doctors.html", doctors=doctors)


@bp.route("/doctors/new", methods=["GET", "POST"])
def doctor_new():
    departments = repository.list_departments()
    errors = {}
    if request.method == "POST":
        data, errors = validate_doctor(request.form, {department["department_id"] for department in departments})
        if data is not None:
            try:
                saved_id = repository.create_doctor(data)
            except repository.DuplicateValueError as error:
                errors[error.field] = error.message
            else:
                if saved_id is None:
                    errors["department_id"] = "Choose an available department."
                else:
                    flash("Doctor created.", "success")
                    return redirect(url_for("admin.doctors"))
    values = _form_values()
    unavailable_department = None
    if errors.get("department_id") and values.get("department_id") not in (None, ""):
        unavailable_department = f"Unavailable department (ID {values['department_id']})"
    return render_template(
        "admin/doctor_form.html",
        doctor=values,
        dob_value=_date_value(values.get("dob")),
        departments=departments,
        mode="create",
        department_notice=None,
        unavailable_department=unavailable_department,
        errors=errors,
    ), (400 if errors else 200)


@bp.route("/doctors/<int:id>/edit", methods=["GET", "POST"])
def doctor_edit(id):
    doctor = repository.get_doctor(id)
    if doctor is None or doctor.get("is_archived"):
        abort(404)

    departments = repository.list_departments()
    department_id = doctor.get("department_id")
    available_department_ids = {department["department_id"] for department in departments}
    unavailable_department = None
    department_notice = None
    current_department = None

    if department_id not in available_department_ids:
        current_department = repository.get_department(department_id) if department_id is not None else None
        if department_id is None:
            unavailable_department = "No department assigned"
            department_notice = "This doctor has no department assignment. It will not be changed by this form."
        elif current_department is None:
            unavailable_department = f"Unavailable department (ID {department_id})"
            department_notice = "This doctor's existing department is missing. Its assignment has been preserved."
        else:
            unavailable_department = f"{current_department['department_name']} (archived)"
            department_notice = "This doctor's existing department is archived. Its assignment has been preserved."

    errors = {}
    if request.method == "POST":
        allowed_department_ids = set(available_department_ids)
        if current_department is not None and current_department.get("is_archived"):
            allowed_department_ids.add(department_id)
        data, errors = validate_doctor(request.form, allowed_department_ids)
        if data is not None:
            try:
                saved_id = repository.update_doctor(id, data)
            except repository.DuplicateValueError as error:
                errors[error.field] = error.message
            else:
                if saved_id is None:
                    current_doctor = repository.get_doctor(id)
                    if current_doctor is None or current_doctor.get("is_archived"):
                        abort(404)
                    errors["department_id"] = "Choose an available department."
                else:
                    flash("Doctor saved.", "success")
                    return redirect(url_for("admin.doctors"))

    values = _form_values(doctor)
    if values.get("department_id") != department_id:
        unavailable_department = None
        department_notice = None
    if errors.get("department_id") and values.get("department_id") not in (None, ""):
        unavailable_department = f"Unavailable department (ID {values['department_id']})"
    return render_template(
        "admin/doctor_form.html",
        doctor=values,
        dob_value=_date_value(values.get("dob")),
        departments=departments,
        mode="edit",
        department_notice=department_notice,
        unavailable_department=unavailable_department,
        errors=errors,
    ), (400 if errors else 200)


@bp.route("/patients")
def patients():
    return render_template(
        "admin/patients.html",
        patients=repository.list_patients(),
    )


@bp.route("/patients/new", methods=["GET", "POST"])
def patient_new():
    errors = {}
    if request.method == "POST":
        data, errors = validate_patient(request.form)
        if data is not None:
            saved_id = repository.create_patient(data)
            if saved_id is None:
                abort(409)
            flash("Patient created.", "success")
            return redirect(url_for("admin.patients"))
    values = _form_values()
    return render_template(
        "admin/patient_form.html",
        patient=values,
        dob_value=_date_value(values.get("dob")),
        mode="create",
        errors=errors,
    ), (400 if errors else 200)


@bp.route("/patients/<int:id>/edit", methods=["GET", "POST"])
def patient_edit(id):
    patient = repository.get_patient(id)
    if patient is None or patient.get("is_archived"):
        abort(404)

    errors = {}
    if request.method == "POST":
        data, errors = validate_patient(request.form)
        if data is not None:
            saved_id = repository.update_patient(id, data)
            if saved_id is None:
                abort(404)
            flash("Patient saved.", "success")
            return redirect(url_for("admin.patients"))
    values = _form_values(patient)
    return render_template(
        "admin/patient_form.html",
        patient=values,
        dob_value=_date_value(values.get("dob")),
        mode="edit",
        errors=errors,
    ), (400 if errors else 200)


@bp.route("/users")
def users():
    return render_template(
        "admin/users.html",
        users=repository.list_users(),
    )

 # --- User accounts (Aarshi) -------------------------------------------------
def _people_without_accounts():
    """Doctors and patients that can still be given an account."""
    doctors = [d for d in repository.list_doctors() if d.get("user_id") is None]
    patients = [p for p in repository.list_patients() if p.get("user_id") is None]
    return doctors, patients


@bp.route("/users/new", methods=["GET", "POST"])
def user_new():
    doctors, patients = _people_without_accounts()
    errors = {}
    if request.method == "POST":
        data, errors = validate_account(
            request.form,
            {d["doctor_id"] for d in doctors},
            {p["patient_id"] for p in patients},
        )
        if data:
            try:
                repository.create_user(**data)
            except repository.DuplicateEmailError as error:
                errors["email"] = str(error)
            except repository.AccountLinkError as error:
                errors["doctor_id" if data["role"] == "doctor" else "patient_id"] = str(error)
            else:
                flash("Account created.", "success")
                return redirect(url_for("admin.users"))
    return render_template(
        "admin/user_form.html",
        doctors=doctors,
        patients=patients,
        form=request.form,
        errors=errors,
    ), (400 if errors else 200)


@bp.route("/users/<int:user_id>/active", methods=["POST"])
def user_set_active(user_id):
    active = request.form.get("active") == "1"
    if user_id == g.user["user_id"] and not active:
        flash("You can't disable your own account.", "warning")
    else:
        try:
            changed = repository.set_user_active(user_id, active)
        except repository.AccountLinkError as error:
            flash(str(error), "warning")
        else:
            if not changed:
                abort(404)
            flash("Account enabled." if active else "Account disabled.", "success")
    return redirect(url_for("admin.users"))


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

# --- Booking (Senuri) ------------------------------------------------------

def _to_int(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


@bp.route("/appointments")
def appointments():
    return render_template("admin/appointments.html",
                           appointments=repository.list_appointments(),
                           today=date.today())


@bp.route("/appointments/new", methods=["GET", "POST"])
def book_appointment():
    errors = {}

    if request.method == "POST":
        patient_id = _to_int(request.form.get("patient_id"))  # admins choose the patient
        booking, errors = parse_booking_form(request.form, patient_id)
        if booking:
            try:
                repository.create_appointment(
                    **booking, booked_by_user_id=g.user["user_id"])
            except repository.SlotTakenError as error:
                errors["time"] = str(error)
            else:
                flash("Appointment booked.", "success")
                return redirect(url_for("admin.appointments"))

    page = render_template(
        "shared/book_appointment.html",
        patients=repository.list_patients(),
        doctors=repository.list_doctors(),
        slot_times=SLOT_TIMES,
        form=request.form,
        errors=errors,
        min_date=date.today().isoformat(),
        back_url=url_for("admin.appointments"),
    )
    return page, (400 if errors else 200)


@bp.route("/appointments/<int:appointment_id>/cancel", methods=["POST"])
def cancel_appointment(appointment_id):
    if repository.get_appointment(appointment_id) is None:
        abort(404)

    if repository.cancel_appointment(appointment_id, "Cancelled by admin"):
        flash("Appointment cancelled.", "success")
    else:
        flash("That appointment can no longer be cancelled.", "warning")
    return redirect(url_for("admin.appointments"))