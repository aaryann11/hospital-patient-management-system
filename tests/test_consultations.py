"""Consultation and prescription saving, against the real hospital_test database.

hospital_test is rebuilt once per test run, so every test makes its OWN past
appointment for Dr John Smith (doctor 1) instead of using the demo ones."""
from datetime import date, timedelta

import pytest

from conftest import login
from app.data import repository
from app.db import get_db

JOHN = ("john.smith@gmail.com", "demo1234")     # doctor 1
KAREN = ("karen.doe@gmail.com", "demo1234")     # doctor 2

_next_slot = iter(range(1, 200))


def past_appointment(app, days_ago=None, status="scheduled"):
    """A past appointment for doctor 1 and patient 2 (Anne), on its own day so none overlap."""
    days = days_ago if days_ago is not None else 100 + next(_next_slot)
    with app.app_context():
        db = get_db()
        with db.cursor() as cur:
            cur.execute("""INSERT INTO appointments (patient_id, doctor_id, appointment_date,
                                                      start_time, end_time, status)
                           VALUES (2, 1, %s, '13:00', '13:30', %s) RETURNING appointment_id""",
                        (date.today() - timedelta(days=days), status))
            appointment_id = cur.fetchone()["appointment_id"]
        db.commit()
        return appointment_id


def get(app, function, *args):
    with app.app_context():
        return function(*args)


def medicine_ids(app):
    return [m["medicine_id"] for m in get(app, repository.list_medicines)]


def form(**extra):
    return {"symptoms": "Cough", "diagnosis": "Bronchitis", "treatment_plan": "Rest", "notes": "Review in 1 week",
            **extra}


def test_save_consultation_with_two_medicines(app, client):
    appointment_id = past_appointment(app)
    first, second = medicine_ids(app)[:2]
    login(client, *JOHN)
    response = client.post(f"/doctor/appointments/{appointment_id}/consultation", data=form(
        medicine_id_1=first, dosage_1="1 tablet", frequency_1="Twice daily", duration_days_1="7",
        medicine_id_2=second, dosage_2="5 ml", frequency_2="At night", duration_days_2="5",
        instructions_2="After food"))
    assert response.status_code == 302

    consultation = get(app, repository.get_consultation_for_appointment, appointment_id)
    assert consultation["diagnosis"] == "Bronchitis"
    prescription = get(app, repository.get_prescription_for_consultation, consultation["consultation_id"])
    assert len(prescription["items"]) == 2
    assert prescription["patient_id"] == 2                                   # Anne can see it
    assert get(app, repository.get_appointment, appointment_id)["status"] == "completed"


def test_save_consultation_without_medicines(app, client):
    appointment_id = past_appointment(app)
    login(client, *JOHN)
    assert client.post(f"/doctor/appointments/{appointment_id}/consultation", data=form()).status_code == 302
    consultation = get(app, repository.get_consultation_for_appointment, appointment_id)
    assert get(app, repository.get_prescription_for_consultation, consultation["consultation_id"]) is None


def test_missing_diagnosis_saves_nothing(app, client):
    appointment_id = past_appointment(app)
    login(client, *JOHN)
    response = client.post(f"/doctor/appointments/{appointment_id}/consultation", data=form(diagnosis=""))
    assert response.status_code == 400
    assert b"Diagnosis is required." in response.data
    assert get(app, repository.get_consultation_for_appointment, appointment_id) is None


def test_incomplete_medicine_row_saves_nothing(app, client):
    appointment_id = past_appointment(app)
    login(client, *JOHN)
    response = client.post(f"/doctor/appointments/{appointment_id}/consultation",
                           data=form(medicine_id_1=medicine_ids(app)[0], dosage_1="1 tablet"))
    assert response.status_code == 400
    assert b"Medicine 1: enter how often" in response.data
    assert get(app, repository.get_consultation_for_appointment, appointment_id) is None


def test_failed_item_rolls_back_the_whole_consultation(app):
    """If any part fails, nothing is saved: no consultation without its prescription."""
    appointment_id = past_appointment(app)
    bad_item = {"medicine_id": 999999, "dosage": "1", "frequency": "daily", "duration_days": 1, "instructions": None}
    with app.app_context():
        with pytest.raises(Exception):
            repository.save_consultation(appointment_id, form(), [bad_item])
    assert get(app, repository.get_consultation_for_appointment, appointment_id) is None
    assert get(app, repository.get_appointment, appointment_id)["status"] == "scheduled"


def test_other_doctor_cannot_save(app, client):
    appointment_id = past_appointment(app)
    login(client, *KAREN)
    assert client.post(f"/doctor/appointments/{appointment_id}/consultation", data=form()).status_code == 404
    assert get(app, repository.get_consultation_for_appointment, appointment_id) is None


def test_future_or_cancelled_appointment_cannot_be_recorded(app, client):
    cancelled = past_appointment(app, status="cancelled")
    login(client, *JOHN)
    page = client.get(f"/doctor/appointments/{cancelled}/consultation")
    assert b"Save consultation" not in page.data
    client.post(f"/doctor/appointments/{cancelled}/consultation", data=form())
    assert get(app, repository.get_consultation_for_appointment, cancelled) is None


def test_second_consultation_is_refused(app, client):
    appointment_id = past_appointment(app)
    login(client, *JOHN)
    client.post(f"/doctor/appointments/{appointment_id}/consultation", data=form(diagnosis="First"))
    client.post(f"/doctor/appointments/{appointment_id}/consultation", data=form(diagnosis="Second"))
    assert get(app, repository.get_consultation_for_appointment, appointment_id)["diagnosis"] == "First"


def test_styled_error_pages(client):
    assert b"Page Not Found" in client.get("/no-such-page").data
    login(client, *JOHN)
    response = client.get("/admin/")
    assert response.status_code == 403 and b"Access Denied" in response.data