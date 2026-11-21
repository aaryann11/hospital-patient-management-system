import re
from datetime import date


EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_PATTERN = re.compile(r"^[0-9+()\-\s]{7,20}$")
GENDERS = ("male", "female", "other")


def _text(form, name, label, errors, max_length):
    value = (form.get(name) or "").strip()
    if not value:
        errors[name] = f"{label} is required."
    elif len(value) > max_length:
        errors[name] = f"{label} must be {max_length} characters or fewer."
    return value


def _date_of_birth(form, errors):
    raw = (form.get("dob") or "").strip()
    try:
        value = date.fromisoformat(raw)
    except ValueError:
        errors["dob"] = "Date of birth is required." if not raw else "Enter a valid date."
        return None
    if value > date.today():
        errors["dob"] = "Date of birth can't be in the future."
    elif value.year < 1900:
        errors["dob"] = "Enter a date in 1900 or later."
    return value


def validate_department(form):
    errors = {}
    data = {
        "department_name": _text(form, "department_name", "Department name", errors, 100),
        "extension": _text(form, "extension", "Extension", errors, 10),
    }
    return (None, errors) if errors else (data, {})


def validate_doctor(form, allowed_department_ids):
    errors = {}
    data = {
        "first_name": _text(form, "first_name", "First name", errors, 50),
        "last_name": _text(form, "last_name", "Last name", errors, 50),
        "specialization": _text(form, "specialization", "Specialization", errors, 100),
        "email": _text(form, "email", "Email", errors, 150).lower(),
        "license_number": _text(form, "license_number", "Licence number", errors, 50),
        "dob": _date_of_birth(form, errors),
    }
    if "email" not in errors and not EMAIL_PATTERN.fullmatch(data["email"]):
        errors["email"] = "Enter a valid email address."
    try:
        department_id = int(form.get("department_id") or "")
    except (TypeError, ValueError):
        department_id = None
    data["department_id"] = department_id
    if department_id is None or department_id not in allowed_department_ids:
        errors["department_id"] = "Choose an available department."
    return (None, errors) if errors else (data, {})


def validate_patient(form):
    errors = {}
    data = {
        "first_name": _text(form, "first_name", "First name", errors, 50),
        "last_name": _text(form, "last_name", "Last name", errors, 50),
        "dob": _date_of_birth(form, errors),
        "gender": (form.get("gender") or "").strip(),
        "contact": _text(form, "contact", "Contact number", errors, 20),
    }
    if data["gender"] not in GENDERS:
        errors["gender"] = "Choose a gender."
    if "contact" not in errors and (
        not PHONE_PATTERN.fullmatch(data["contact"])
        or sum(character.isdigit() for character in data["contact"]) < 7
    ):
        errors["contact"] = "Enter a valid phone number with at least 7 digits."
    return (None, errors) if errors else (data, {})