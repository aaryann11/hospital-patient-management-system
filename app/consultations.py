"""This file decides when a consultation may be recorded and checks the form, 
including each medicine row."""
from datetime import date

MEDICINE_ROWS = 3 #Number of medicine rows the form shows

def _text(form, name, label, errors, max_length, required=False):
    value = (form.get(name) or "").strip()
    if required and not value:
        errors[name] = f"{label} is required."
    elif len(value) > max_length:
        errors[name] = f"{label} must be {max_length} characters or fewer."
    return value or None

def can_record(appointment):
    """A consultation can be recorded on or after the visit day, unless it was cancelled or missed."""
    return (appointment.get("status") not in ("cancelled", "no_show")
            and appointment["date"] <= date.today())

def parse_consultation_form(form, medicine_ids):
    """Returns (consultation, items, errors).

    Medicine rows that are completely empty are ignored; a row with anything
    filled in must be complete. errors["medicines"] lists one message per problem row.
    """
    errors = {}
    consultation = {
        "symptoms": _text(form, "symptoms", "Symptoms", errors, 2000),
        "diagnosis": _text(form, "diagnosis", "Diagnosis", errors, 500, required=True),
        "treatment_plan": _text(form, "treatment_plan", "Treatment plan", errors, 2000),
        "notes": _text(form, "notes", "Notes", errors, 2000),
    }

    items, item_errors = [], []
    for row in range(1, MEDICINE_ROWS + 1):
        raw = {field: (form.get(f"{field}_{row}") or "").strip()
               for field in ("medicine_id", "dosage", "frequency", "duration_days", "instructions")}
        if not any(raw.values()):
            continue #unused row
        problems = []
        try:
            medicine_id = int(raw["medicine_id"])
        except ValueError:
            medicine_id = None
        if medicine_id not in medicine_ids:
            problems.append("choose a medicine")
        if not raw["dosage"] or len(raw["dosage"]) > 50:
            problems.append("enter a dosage (up to 50 characters)")
        if not raw["frequency"] or len(raw["frequency"]) > 50:
            problems.append("enter how often (up to 50 characters)")
        try:
            duration = int(raw["duration_days"])
        except ValueError:
            duration = 0
        if not 1 <= duration <= 365:
            problems.append("enter a duration of 1 to 365 days")
        if len(raw["instructions"]) > 500:
            problems.append("keep instructions under 500 characters")
        if problems:
            item_errors.append(f"Medicine {row}: " + ", ".join(problems) + ".")
        else:
            items.append({"medicine_id": medicine_id, "dosage": raw["dosage"], "frequency": raw["frequency"],
                          "duration_days": duration, "instructions": raw["instructions"] or None})
    if item_errors:
        errors["medicines"] = item_errors
    return consultation, items, errors