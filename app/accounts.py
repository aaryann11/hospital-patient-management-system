"""Rules for the admin's "Create account" form."""
import re

import bcrypt

ACCOUNT_ROLES = ("admin", "doctor", "patient")
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s.]+(\.[^@\s.]+)+$")


def hash_password(password):
    """bcrypt hash, stored in users.password_hash. The plain password is
    never stored."""
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def _to_int(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def validate_account(form, free_doctor_ids, free_patient_ids):
    """Check the form. Returns (data, errors); data is ready for
    repository.create_user().

    free_doctor_ids / free_patient_ids: doctors and patients that don't have
    an account yet.
    """
    errors = {}

    email = (form.get("email") or "").strip().lower()
    if not email:
        errors["email"] = "Email is required."
    elif len(email) > 150 or not EMAIL_PATTERN.match(email):
        errors["email"] = "Enter a valid email address."

    role = form.get("role")
    if role not in ACCOUNT_ROLES:
        errors["role"] = "Choose a role."

    doctor_id = patient_id = None
    if role == "doctor":
        doctor_id = _to_int(form.get("doctor_id"))
        if doctor_id not in free_doctor_ids:
            errors["doctor_id"] = "Choose the doctor this account belongs to."
    elif role == "patient":
        patient_id = _to_int(form.get("patient_id"))
        if patient_id not in free_patient_ids:
            errors["patient_id"] = "Choose the patient this account belongs to."

    password = form.get("password") or ""
    if len(password) < 8:
        errors["password"] = "Password must be at least 8 characters."
    elif len(password.encode()) > 72:
        errors["password"] = "Password must be 72 characters or fewer."  # bcrypt's limit
    if form.get("confirm_password") != password:
        errors["confirm_password"] = "Passwords don't match."

    if errors:
        return None, errors
    return {
        "email": email,
        "password_hash": hash_password(password),
        "role": role,
        "doctor_id": doctor_id,
        "patient_id": patient_id,
    }, {}
