import psycopg

from ..db import get_db, query_all, query_one
from ..crypto import decrypt_fields, encrypt

# --------------------------------------------------------------------------
# Departments
# --------------------------------------------------------------------------
_DEPARTMENT_SQL = """
    SELECT dept_id AS department_id, dept_name AS department_name,
           description, extension, phone_no, location, email,
           opening_time, closing_time, head_doctor_id,
           (deleted_at IS NOT NULL) AS is_archived, deleted_at AS archived_at
    FROM departments
"""

def list_departments(include_archived=False):
    return query_all(_DEPARTMENT_SQL + " WHERE %s OR deleted_at IS NULL ORDER BY dept_name",
                     (include_archived,))

def get_department(department_id):
    return query_one(_DEPARTMENT_SQL + " WHERE dept_id = %s", (department_id,))


# --------------------------------------------------------------------------
# Doctors
# --------------------------------------------------------------------------
_DOCTOR_SQL = """
    SELECT d.doctor_id, d.dept_id AS department_id, d.user_id,
           d.first_name, d.last_name, d.specialization, d.email, d.phone,
           d.qualification, d.biography, d.room_id, d.dob, d.gender, d.license_number,
           dep.dept_name AS department_name, r.room_number,
           (d.deleted_at IS NOT NULL) AS is_archived, d.deleted_at AS archived_at
    FROM doctors d
    JOIN departments dep ON dep.dept_id = d.dept_id
    LEFT JOIN rooms r    ON r.room_id   = d.room_id
"""


def list_doctors(include_archived=False):
    return query_all(_DOCTOR_SQL + " WHERE %s OR d.deleted_at IS NULL ORDER BY d.last_name, d.first_name",
                     (include_archived,))

def get_doctor(doctor_id):
    return query_one(_DOCTOR_SQL + " WHERE d.doctor_id = %s", (doctor_id,))

# --------------------------------------------------------------------------
# Patients
# --------------------------------------------------------------------------
_PATIENT_SQL = """
    SELECT patient_id, user_id, first_name, last_name, dob, gender, blood_group,
           contact, email, address, city, province_state, postal_code,
           emergency_contact_name, emergency_contact_phone, allergies,
           (deleted_at IS NOT NULL) AS is_archived, deleted_at AS archived_at
    FROM patients
"""

def list_patients(include_archived=False):
    rows = query_all(_PATIENT_SQL + " WHERE %s OR deleted_at IS NULL ORDER BY last_name, first_name",
                     (include_archived,))
    return [decrypt_fields(row, "contact") for row in rows]

def get_patient(patient_id):
    return decrypt_fields(query_one(_PATIENT_SQL + " WHERE patient_id = %s", (patient_id,)), "contact")

# Admin create and edit
class DuplicateValueError(Exception):
    def __init__(self, field, message):
        super().__init__(message)
        self.field = field
        self.message = message


_ADMIN_UNIQUE_FIELDS = {
    "departments_dept_name_key": ("department_name", "A department with this name already exists."),
    "doctors_email_key": ("email", "This email is already used by another doctor."),
    "doctors_license_number_key": ("license_number", "This licence number is already registered."),
}


def _save_admin_record(sql, params):
    connection = get_db()
    try:
        with connection.cursor() as cursor:
            cursor.execute(sql, params)
            row = cursor.fetchone()
        connection.commit()
    except psycopg.errors.UniqueViolation as error:
        connection.rollback()
        duplicate = _ADMIN_UNIQUE_FIELDS.get(error.diag.constraint_name)
        if duplicate is None:
            raise
        raise DuplicateValueError(*duplicate) from error
    except psycopg.Error:
        connection.rollback()
        raise
    return next(iter(row.values())) if row is not None else None


def create_department(data):
    return _save_admin_record(
        "INSERT INTO departments (dept_name, extension) VALUES (%s, %s) RETURNING dept_id",
        (data["department_name"], data["extension"]),
    )


def update_department(department_id, data):
    return _save_admin_record(
        "UPDATE departments SET dept_name = %s, extension = %s WHERE dept_id = %s AND deleted_at IS NULL RETURNING dept_id",
        (data["department_name"], data["extension"], department_id),
    )


def create_doctor(data):
    return _save_admin_record(
        """INSERT INTO doctors (dept_id, first_name, last_name, dob, email, specialization, license_number)
              SELECT dept_id, %s, %s, %s, %s, %s, %s FROM departments
              WHERE dept_id = %s AND deleted_at IS NULL RETURNING doctor_id""",
          (data["first_name"], data["last_name"], data["dob"], data["email"],
            data["specialization"], data["license_number"], data["department_id"]),
    )


def update_doctor(doctor_id, data):
    return _save_admin_record(
        """UPDATE doctors SET dept_id = %s, first_name = %s, last_name = %s, dob = %s,
           email = %s, specialization = %s, license_number = %s
                     WHERE doctor_id = %s AND deleted_at IS NULL
                         AND EXISTS (SELECT 1 FROM departments
                                                 WHERE dept_id = %s AND (deleted_at IS NULL OR dept_id = doctors.dept_id))
                     RETURNING doctor_id""",
        (data["department_id"], data["first_name"], data["last_name"], data["dob"],
                 data["email"], data["specialization"], data["license_number"], doctor_id, data["department_id"]),
    )


def create_patient(data):
    return _save_admin_record(
        """INSERT INTO patients (first_name, last_name, dob, gender, contact)
           VALUES (%s, %s, %s, %s, %s) RETURNING patient_id""",
        (data["first_name"], data["last_name"], data["dob"], data["gender"], encrypt(data["contact"])),
    )


def update_patient(patient_id, data):
    return _save_admin_record(
        """UPDATE patients SET first_name = %s, last_name = %s, dob = %s, gender = %s, contact = %s
           WHERE patient_id = %s AND deleted_at IS NULL RETURNING patient_id""",
        (data["first_name"], data["last_name"], data["dob"], data["gender"], encrypt(data["contact"]), patient_id),
    )

# --------------------------------------------------------------------------
# Appointments
# --------------------------------------------------------------------------
_APPOINTMENT_SQL = """
    SELECT a.appointment_id, a.patient_id, a.doctor_id, d.dept_id AS department_id,
           a.appointment_date AS date, a.start_time AS time, a.end_time,
           a.status, a.appointment_type, a.reason_for_visit,
           p.first_name || ' ' || p.last_name           AS patient_name,
           'Dr. ' || d.first_name || ' ' || d.last_name AS doctor_name,
           dep.dept_name                                AS department_name
    FROM appointments a
    JOIN patients p      ON p.patient_id = a.patient_id
    JOIN doctors d       ON d.doctor_id  = a.doctor_id
    JOIN departments dep ON dep.dept_id  = d.dept_id
    WHERE a.deleted_at IS NULL
"""

def list_appointments(doctor_id=None, patient_id=None):
    # "%s IS NULL OR ..." means: if no doctor_id was given, don't filter by doctor.
    return query_all(
        _APPOINTMENT_SQL
        + " AND (%s::int IS NULL OR a.doctor_id = %s)"
        + " AND (%s::int IS NULL OR a.patient_id = %s)"
        + " ORDER BY a.appointment_date, a.start_time",
        (doctor_id, doctor_id, patient_id, patient_id),
    )

def get_appointment(appointment_id):
    return query_one(_APPOINTMENT_SQL + " AND a.appointment_id = %s", (appointment_id,))

# --------------------------------------------------------------------------
# Archive, restore and purge (Shubh)
# --------------------------------------------------------------------------
# Record type -> (table, ID column). Table and column names can't be sent as %s,
# so only names from this fixed list are ever put into the SQL.
ARCHIVE_TABLES = {
    "department": ("departments", "dept_id"),
    "doctor": ("doctors", "doctor_id"),
    "patient": ("patients", "patient_id"),
}


class RecordInUseError(Exception):
    """The record can't be archived or purged because other records still depend on it."""


def _table(kind):
    if kind not in ARCHIVE_TABLES:
        raise ValueError(f"Unknown record type: {kind}")
    table, key = ARCHIVE_TABLES[kind]
    return psycopg.sql.Identifier(table), psycopg.sql.Identifier(key)


def _has_upcoming_appointments(cur, kind, record_id):
    if kind not in ("doctor", "patient"):
        return False
    cur.execute(
        psycopg.sql.SQL("""SELECT 1 FROM appointments
WHERE {} = %s AND status IN ('scheduled', 'confirmed')
AND appointment_date >= CURRENT_DATE AND deleted_at IS NULL
LIMIT 1""").format(psycopg.sql.Identifier(f"{kind}_id")),
        (record_id,),
    )
    return cur.fetchone() is not None


def archive_record(kind, record_id):
    """Hide a record (set deleted_at). Returns False if it doesn't exist or is already archived."""
    table, key = _table(kind)
    db = get_db()
    with db.cursor() as cur:
        if _has_upcoming_appointments(cur, kind, record_id):
            raise RecordInUseError("Cancel their upcoming appointments before archiving.")
        cur.execute(
            psycopg.sql.SQL("""UPDATE {} SET deleted_at = NOW()
WHERE {} = %s AND deleted_at IS NULL RETURNING 1""").format(table, key),
            (record_id,),
        )
        changed = cur.fetchone() is not None
        db.commit()
        return changed


def restore_record(kind, record_id):
    """Bring an archived record back. Returns False if it isn't archived."""
    table, key = _table(kind)
    db = get_db()
    with db.cursor() as cur:
        cur.execute(
            psycopg.sql.SQL("""UPDATE {} SET deleted_at = NULL
WHERE {} = %s AND deleted_at IS NOT NULL
RETURNING 1""").format(table, key),
            (record_id,),
        )
        changed = cur.fetchone() is not None
        db.commit()
        return changed


def purge_record(kind, record_id):
    """Permanently delete an ARCHIVED record. Raises RecordInUseError if anything still refers to it."""
    table, key = _table(kind)
    db = get_db()
    try:
        with db.cursor() as cur:
            cur.execute(
                psycopg.sql.SQL("""DELETE FROM {} WHERE {} = %s AND deleted_at IS NOT NULL
RETURNING 1""").format(table, key),
                (record_id,),
            )
            deleted = cur.fetchone() is not None
            db.commit()
    except psycopg.errors.ForeignKeyViolation:
        db.rollback()
        raise RecordInUseError(
            "This record is still linked to other records (such as appointments, prescriptions, "
            "doctors or rooms), so it can't be deleted. It stays archived."
        )
    return deleted


# --------------------------------------------------------------------------
# Consultations and prescriptions
# --------------------------------------------------------------------------
def get_consultation_for_appointment(appointment_id):
    return decrypt_fields(query_one(
        """SELECT consultation_id, appointment_id, consultation_date,
                  symptoms, diagnosis, treatment_plan, notes AS doctor_notes,
                  temperature_c, blood_pressure, heart_rate_bpm, weight_kg, height_cm,
                  follow_up_date
           FROM consultations WHERE appointment_id = %s""",
        (appointment_id,),
    ), "diagnosis")

#Consultation creation and management logic

class ConsultationExistsError(Exception):
    """This appointment already has a consultation (Only one per appointment)."""

def list_medicines():
    return query_all(
        """SELECT medicine_id, medicine_name, generic_name, form, strength
           FROM medicines WHERE is_active ORDER BY medicine_name, strength"""
    )

def save_consultation(appointment_id, consultation, items):
    """Save a consultation, its prescription and every item, and mark the appointment
    completed, all in ONE transaction: either everything is saved or nothing is.

    consultation: dict with symptoms, diagnosis, treatment_plan, notes.
    items: list of dicts with medicine_id, dosage, frequency, duration_days, instructions
           (an empty list means no prescription).
    Returns the new consultation_id.
    """
    db = get_db()
    try:
        with db.cursor() as cur:
            cur.execute(
                """INSERT INTO consultations (appointment_id, symptoms, diagnosis, treatment_plan, notes)
                   VALUES (%s, %s, %s, %s, %s) RETURNING consultation_id""",
                   (appointment_id, consultation["symptoms"], encrypt(consultation["diagnosis"]),
                    consultation["treatment_plan"], consultation["notes"])
            )
            consultation_id = cur.fetchone()["consultation_id"]
            if items:
                cur.execute(
                    """INSERT INTO prescriptions (consultation_id, patient_id)
                       SELECT %s, patient_id FROM appointments WHERE appointment_id = %s
                       RETURNING prescription_id""",
                       (consultation_id, appointment_id)
                )
                prescription_id = cur.fetchone()["prescription_id"]
                for item in items:
                    cur.execute(
                        """INSERT INTO prescription_items
                           (prescription_id, medicine_id, dosage, frequency, duration_days, instructions)
                           VALUES (%s, %s, %s, %s, %s, %s)""",
                        (prescription_id, item["medicine_id"], item["dosage"], item["frequency"],
                         item["duration_days"], item["instructions"]),
                    )
            cur.execute("UPDATE appointments SET status = 'completed' WHERE appointment_id = %s",
            (appointment_id,))
        db.commit()
    except psycopg.errors.UniqueViolation:
        db.rollback()
        raise ConsultationExistsError("A consultation was already recorded for this appointment.")
    except Exception:
        db.rollback()
        raise
    return consultation_id



def _prescription_items(prescription_id):
    return query_all(
        """SELECT i.item_id, i.prescription_id, m.medicine_name, m.strength,
                  i.dosage, i.frequency, i.duration_days,
                  i.duration_days || ' days' AS duration, i.instructions
           FROM prescription_items i
           JOIN medicines m ON m.medicine_id = i.medicine_id
           WHERE i.prescription_id = %s
           ORDER BY i.item_id""",
        (prescription_id,),
    )

# prescription -> consultation -> appointment -> doctor, so each prescription
# knows its patient (for ownership checks), diagnosis and doctor.
_PRESCRIPTION_SQL = """
    SELECT rx.prescription_id, rx.consultation_id, rx.patient_id, rx.status,
           rx.issue_date::timestamp AS issued_at, rx.notes,
           c.diagnosis,
           'Dr. ' || d.first_name || ' ' || d.last_name AS doctor_name
    FROM prescriptions rx
    JOIN consultations c ON c.consultation_id = rx.consultation_id
    JOIN appointments a  ON a.appointment_id  = c.appointment_id
    JOIN doctors d       ON d.doctor_id       = a.doctor_id
"""

def _with_items(prescription):
    if prescription is not None:
        decrypt_fields(prescription, "diagnosis")
        prescription["items"] = _prescription_items(prescription["prescription_id"])
    return prescription

def get_prescription_for_consultation(consultation_id):
    return _with_items(query_one(_PRESCRIPTION_SQL + " WHERE rx.consultation_id = %s", (consultation_id,)))

def get_prescription(prescription_id):
    return _with_items(query_one(_PRESCRIPTION_SQL + " WHERE rx.prescription_id = %s", (prescription_id,)))

def list_prescriptions_for_patient(patient_id):
    rows = query_all(_PRESCRIPTION_SQL + " WHERE rx.patient_id = %s ORDER BY rx.issue_date DESC",
                     (patient_id,))
    return [_with_items(rx) for rx in rows]


def get_patient_history(patient_id):
    """One entry per appointment, newest first."""
    timeline = []
    for appt in reversed(list_appointments(patient_id=patient_id)):
        consultation = get_consultation_for_appointment(appt["appointment_id"])
        prescription = None
        if consultation:
            prescription = get_prescription_for_consultation(consultation["consultation_id"])
        timeline.append({
            "appointment": appt,
            "consultation": consultation,   # None if not seen yet
            "prescription": prescription,   # None if nothing prescribed
        })
    return timeline

# --------------------------------------------------------------------------
# User accounts (Aarshi)
# --------------------------------------------------------------------------
class DuplicateEmailError(Exception):
    """Another account already uses this email."""


class AccountLinkError(Exception):
    """The doctor or patient already has an account, or doesn't exist."""


def _free_username(cur, email):
    """The users table needs a unique username: the part of the email before
    @, plus a number if taken."""
    base = email.split("@")[0][:40] or "user"
    candidate, number = base, 1
    while True:
        cur.execute("SELECT 1 FROM users WHERE username = %s", (candidate,))
        if cur.fetchone() is None:
            return candidate
        number += 1
        candidate = f"{base}{number}"


def create_user(email, password_hash, role, doctor_id=None, patient_id=None):
    """Create a login account and link it to its doctor or patient, all in
    one transaction.

    Returns the new user_id. Raises DuplicateEmailError or AccountLinkError.
    """
    db = get_db()
    try:
        with db.cursor() as cur:
            username = _free_username(cur, email)
            cur.execute(
                """INSERT INTO users (role_id, username, email, password_hash)
                   SELECT role_id, %s, %s, %s FROM roles WHERE role_name = %s
                   RETURNING user_id""",
                (username, email, password_hash, role),
            )
            row = cur.fetchone()
            if row is None:
                raise ValueError(f"Unknown role: {role}")
            user_id = row["user_id"]

            if role == "doctor":
                cur.execute(
                    """UPDATE doctors SET user_id = %s
                       WHERE doctor_id = %s AND user_id IS NULL AND deleted_at IS NULL
                       RETURNING doctor_id""",
                    (user_id, doctor_id),
                )
                if cur.fetchone() is None:
                    raise AccountLinkError("That doctor already has an account. Choose another.")
            elif role == "patient":
                cur.execute(
                    """UPDATE patients SET user_id = %s
                       WHERE patient_id = %s AND user_id IS NULL AND deleted_at IS NULL
                       RETURNING patient_id""",
                    (user_id, patient_id),
                )
                if cur.fetchone() is None:
                    raise AccountLinkError("That patient already has an account. Choose another.")
        db.commit()
    except psycopg.errors.UniqueViolation:
        db.rollback()
        raise DuplicateEmailError("An account with this email already exists.")
    except (AccountLinkError, ValueError):
        db.rollback()  # undo the half-made account too
        raise
    return user_id


def set_user_active(user_id, active):
    """Enable or disable an account. Returns False if there's no such user."""
    db = get_db()
    with db.cursor() as cur:
        cur.execute(
            """UPDATE users SET is_active = %s WHERE user_id = %s AND deleted_at IS NULL
               AND (NOT %s OR (
                   NOT EXISTS (SELECT 1 FROM doctors WHERE doctors.user_id = users.user_id AND doctors.deleted_at IS NOT NULL)
                   AND NOT EXISTS (SELECT 1 FROM patients WHERE patients.user_id = users.user_id AND patients.deleted_at IS NOT NULL)
                   AND EXISTS (SELECT 1 FROM roles WHERE roles.role_id = users.role_id
                       AND (roles.role_name <> 'doctor' OR EXISTS (
                           SELECT 1 FROM doctors WHERE doctors.user_id = users.user_id
                           AND doctors.deleted_at IS NULL AND doctors.is_active IS TRUE))
                       AND (roles.role_name <> 'patient' OR EXISTS (
                           SELECT 1 FROM patients WHERE patients.user_id = users.user_id
                           AND patients.deleted_at IS NULL AND patients.is_active IS TRUE)))
               )) RETURNING user_id""",
            (active, user_id, active),
        )
        changed = cur.fetchone() is not None
        if active and not changed:
            cur.execute(
                "SELECT 1 FROM users WHERE user_id = %s AND deleted_at IS NULL",
                (user_id,),
            )
            if cur.fetchone() is not None:
                db.rollback()
                raise AccountLinkError("Restore or link an active profile before enabling its account.")
    db.commit()
    return changed


#--------------------------------------------------------------------------
# Users (login)
# --------------------------------------------------------------------------
# One query shape for every user lookup. The role comes from roles; doctor_id and
# patient_id come from whichever profile row points at this user.
_USER_SQL = """
    SELECT u.user_id, u.email, u.password_hash, u.is_active,
           (d.deleted_at IS NOT NULL OR p.deleted_at IS NOT NULL) AS profile_archived,
           ((r.role_name = 'doctor' AND (d.doctor_id IS NULL OR d.deleted_at IS NOT NULL OR d.is_active IS NOT TRUE))
            OR (r.role_name = 'patient' AND (p.patient_id IS NULL OR p.deleted_at IS NOT NULL OR p.is_active IS NOT TRUE))) AS profile_unavailable,
           r.role_name AS role,
           d.doctor_id, p.patient_id,
           COALESCE('Dr. ' || d.first_name || ' ' || d.last_name,
                    p.first_name || ' ' || p.last_name,
                    INITCAP(r.role_name)) AS display_name
    FROM users u
    JOIN roles r         ON r.role_id = u.role_id
    LEFT JOIN doctors d  ON d.user_id = u.user_id
    LEFT JOIN patients p ON p.user_id = u.user_id
    WHERE u.deleted_at IS NULL
"""

def list_users():
    users = query_all(_USER_SQL + " ORDER BY r.role_name, u.email")
    for u in users:
        u.pop("password_hash", None)   # never send password hashes to a page
    return users


def get_user_by_id(user_id):
    return query_one(_USER_SQL + " AND u.user_id = %s", (user_id,))


def get_user_by_email(email):
    email = (email or "").strip()
    return query_one(_USER_SQL + " AND lower(u.email) = lower(%s)", (email,))


# --------------------------------------------------------------------------
# Booking (Senuri)
# --------------------------------------------------------------------------
class SlotTakenError(Exception):
    """The doctor already has an appointment that overlaps this time."""


def create_appointment(patient_id, doctor_id, date, start_time, end_time,
                       reason, booked_by_user_id):
    """Book an appointment and return its new ID. Raises SlotTakenError if
    the time is taken."""
    db = get_db()
    try:
        with db.cursor() as cur:
            cur.execute(
                """INSERT INTO appointments (patient_id, doctor_id,
                                             appointment_date, start_time,
                                             end_time, reason_for_visit,
                                             booked_by_user_id)
                   VALUES (%s, %s, %s, %s, %s, %s, %s)
                   RETURNING appointment_id""",
                (patient_id, doctor_id, date, start_time, end_time, reason,
                 booked_by_user_id),
            )
            appointment_id = cur.fetchone()["appointment_id"]
        db.commit()
    except psycopg.errors.ExclusionViolation:
        # The no_doctor_overlap constraint in the schema refused it.
        db.rollback()
        raise SlotTakenError("That time is already taken. Please choose another.")
    return appointment_id


def cancel_appointment(appointment_id, reason):
    """Cancel an upcoming appointment. Returns False if it is past, finished
    or already cancelled."""
    db = get_db()
    with db.cursor() as cur:
        cur.execute(
            """UPDATE appointments
               SET status = 'cancelled', cancel_reason = %s
               WHERE appointment_id = %s
                 AND status IN ('scheduled', 'confirmed')
                 AND appointment_date >= CURRENT_DATE
               RETURNING appointment_id""",
            (reason, appointment_id),
        )
        changed = cur.fetchone() is not None
    db.commit()
    return changed


APPOINTMENT_STATUSES = ("scheduled", "confirmed", "checked_in", "in_progress",
                        "completed", "cancelled", "no_show")


def update_appointment_status(appointment_id, status):
    """Set an appointment's status (for example 'completed' after a
    consultation)."""
    if status not in APPOINTMENT_STATUSES:
        raise ValueError(f"Unknown status: {status}")
    db = get_db()
    with db.cursor() as cur:
        cur.execute(
            "UPDATE appointments SET status = %s "
            "WHERE appointment_id = %s RETURNING appointment_id",
            (status, appointment_id),
        )
        changed = cur.fetchone() is not None
    db.commit()
    return changed