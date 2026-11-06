from . import sample_data as sd
from ..db import query_one

def list_departments(include_archived = False):
    # TODO(schema): SELECT * FROM departments WHERE is_archived = false ORDER BY department_name or whatever query to get all departments

    rows = [d for d in sd.DEPARTMENTS if include_archived or not d["is_archived"]]
    return [dict(d) for d in rows]

def get_department(department_id):
    # TODO(schema): SELECT * FROM departments WHERE department_id = %s or whatever query

    for d in sd.DEPARTMENTS:
        if d["department_id"] == department_id:
            return dict(d)

    return None #TODO error 404 route

def list_doctors(include_archived = False):
    # TODO(schema): SELECT * FROM doctors WHERE is_archived = false ORDER BY doctor_name or whatever query to get all doctors
    
    rows = [d for d in sd.DOCTORS if include_archived or not d["is_archived"]]
    return [dict(d) for d in rows]

def get_doctor(doctor_id):
    # TODO(schema): SELECT * FROM doctors WHERE doctor_id = %s or whatever query

    for d in sd.DOCTORS:
        if d["doctor_id"] == doctor_id:
            return dict(d)

    return None #TODO error 404 route

def list_patients(include_archived = False):
    # TODO(schema): SELECT * FROM patients WHERE is_archived = false ORDER BY patient_name or whatever query to get all patients
    
    rows = [d for d in sd.PATIENTS if include_archived or not d["is_archived"]]
    return [dict(d) for d in rows]

def get_patient(patient_id):
    # TODO(schema): SELECT * FROM doctors WHERE doctor_id = %s or whatever query

    for d in sd.PATIENTS:
        if d["patient_id"] == patient_id:
            return dict(d)

    return None #TODO error 404 route

def list_appointments(doctor_id = None, patient_id = None):
    # TODO(schema): SELECT * FROM patients WHERE doctor_id = sth AND patient_id = sth ORDER BY patient_name or whatever query to get all appointments
    
    rows = [
        a for a in sd.APPOINTMENTS
        if (doctor_id is None or a["doctor_id"] == doctor_id)
        and (patient_id is None or a["patient_id"] == patient_id)
    ]
    rows.sort(key=lambda a: (a["date"], a["time"])) 

    result = []
    for a in rows:
        a = dict(a)
        patient = get_patient(a["patient_id"])
        doctor = get_doctor(a["doctor_id"])
        department = get_department(a["department_id"])
        a["patient_name"] = f"{patient['first_name']} {patient['last_name']}" if patient else "—"
        a["doctor_name"] = f"Dr. {doctor['first_name']} {doctor['last_name']}" if doctor else "—"
        a["department_name"] = department["department_name"] if department else "—"
        result.append(a)
    return result

def get_consultation_for_appointment(appointment_id):
    # TODO(schema): SELECT * FROM consultations WHERE appointment_id = %s
    for c in sd.CONSULTATIONS:
        if c["appointment_id"] == appointment_id:
            return dict(c)
    return None


def get_prescription_for_consultation(consultation_id):
    # TODO(schema): SELECT * FROM prescriptions WHERE consultation_id = %s
    for p in sd.PRESCRIPTIONS:
        if p["consultation_id"] == consultation_id:
            p = dict(p)
            p["items"] = [dict(i) for i in sd.PRESCRIPTION_ITEMS
                          if i["prescription_id"] == p["prescription_id"]]
            return p
    return None

def get_patient_history(patient_id):
    #One entry per appointment, newest first
    # TODO(schema): appointments LEFT JOIN consultations LEFT JOIN prescriptions WHERE patient_id = %s
    timeline = []
    for appt in list_appointments(patient_id=patient_id):
        consultation = get_consultation_for_appointment(appt["appointment_id"])
        prescription = None
        if consultation:
            prescription = get_prescription_for_consultation(consultation["consultation_id"])
        timeline.append({
            "appointment": appt,
            "consultation": consultation,      # None if not seen yet
            "prescription": prescription,      # None if nothing prescribed
        })
    timeline.reverse()
    return timeline

def list_users():
    # TODO(schema): SELECT user_id, email, role, display_name, is_active FROM users ORDER BY role, email
    users = [dict(u) for u in sd.USERS]
    for u in users:
        u.pop("password_hash", None)    # never send password hashes to a page
    return sorted(users, key=lambda u: (u["role"], u["email"]))


_USER_SQL = """
    SELECT u.user_id, u.email, u.password_hash, u.is_active,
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


def get_user_by_id(user_id):
    return query_one(_USER_SQL + " AND u.user_id = %s", (user_id,))


def get_user_by_email(email):
    email = (email or "").strip()
    return query_one(_USER_SQL + " AND lower(u.email) = lower(%s)", (email,))


def get_appointment(appointment_id):
    # TODO(schema): SELECT ... FROM appointments JOIN patients ... JOIN doctors ... WHERE appointment_id = %s
    # Reuses list_appointments() so the result has the same name keys (patient_name, doctor_name, ...)
    for a in list_appointments():
        if a["appointment_id"] == appointment_id:
            return a
    return None


def get_prescription(prescription_id):
    """One prescription with its items, plus who it belongs to.

    patient_id is added so a route can check the prescription belongs
    to the logged-in patient before showing it.
    """
    # TODO(schema): prescriptions JOIN consultations JOIN appointments WHERE prescription_id = %s
    for p in sd.PRESCRIPTIONS:
        if p["prescription_id"] == prescription_id:
            p = dict(p)
            p["items"] = [dict(i) for i in sd.PRESCRIPTION_ITEMS
                          if i["prescription_id"] == prescription_id]
            # follow the chain back: prescription -> consultation -> appointment
            consultation = next((c for c in sd.CONSULTATIONS
                                 if c["consultation_id"] == p["consultation_id"]), None)
            appointment = get_appointment(consultation["appointment_id"]) if consultation else None
            p["diagnosis"] = consultation["diagnosis"] if consultation else None
            p["patient_id"] = appointment["patient_id"] if appointment else None
            p["doctor_name"] = appointment["doctor_name"] if appointment else None
            return p
    return None


def list_prescriptions_for_patient(patient_id):
    # TODO(schema): prescriptions JOIN consultations JOIN appointments WHERE patient_id = %s ORDER BY issued_at DESC
    # The history already finds every prescription for this patient, newest first
    return [get_prescription(entry["prescription"]["prescription_id"])
            for entry in get_patient_history(patient_id)
            if entry["prescription"]]
