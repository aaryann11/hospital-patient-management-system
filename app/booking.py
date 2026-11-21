"""Booking rules shared by the patient and admin booking pages.

Both pages call parse_booking_form(), so the rules live in one place.
"""
from datetime import date, datetime, time, timedelta

from .data import repository

SLOT_MINUTES = 30

# Half-hour slots from 09:00 to 16:30 (the last appointment ends at 17:00).
SLOT_TIMES = [
    time(9, 0), time(9, 30), time(10, 0), time(10, 30),
    time(11, 0), time(11, 30), time(12, 0), time(12, 30),
    time(13, 0), time(13, 30), time(14, 0), time(14, 30),
    time(15, 0), time(15, 30), time(16, 0), time(16, 30),
]


def _to_int(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def parse_booking_form(form, patient_id):
    """Check the booking form. Returns (booking, errors).

    booking is a dict ready for repository.create_appointment(), or None if
    there were errors. errors maps a field name to the message shown next to
    it.
    """
    errors = {}

    patient = repository.get_patient(patient_id) if patient_id else None
    if patient is None or patient["is_archived"]:
        errors["patient_id"] = "Choose a patient."

    doctor_id = _to_int(form.get("doctor_id"))
    doctor = repository.get_doctor(doctor_id) if doctor_id else None
    if doctor is None or doctor["is_archived"]:
        errors["doctor_id"] = "Choose a doctor."

    try:
        day = date.fromisoformat(form.get("date", ""))
    except ValueError:
        day = None
        errors["date"] = "Choose a date."
    else:
        if day < date.today():
            errors["date"] = "Choose today or a future date."
        elif day.weekday() >= 5:
            errors["date"] = "Appointments are available Monday to Friday."

    try:
        start = time.fromisoformat(form.get("time", ""))
    except ValueError:
        start = None
    if start not in SLOT_TIMES:
        errors["time"] = "Choose a time from the list."
    elif day == date.today() and start <= datetime.now().time():
        errors["time"] = "That time has already passed today."

    reason = (form.get("reason") or "").strip()
    if len(reason) > 500:
        errors["reason"] = "Keep the reason under 500 characters."

    if errors:
        return None, errors

    end = (datetime.combine(day, start) + timedelta(minutes=SLOT_MINUTES)).time()
    return {
        "patient_id": patient_id,
        "doctor_id": doctor_id,
        "date": day,
        "start_time": start,
        "end_time": end,
        "reason": reason or None,
    }, {}