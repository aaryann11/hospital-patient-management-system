"""Booking tests. They run against hospital_test, rebuilt once per test run,
so every test books its OWN date and time to avoid clashing with the
others."""
from datetime import date, timedelta

from conftest import login
from app.data import repository

PASSWORD = "demo1234"
ADMIN = ("admin@hms.local", PASSWORD)
PATIENT = ("mark.hamil@example.com", PASSWORD)           # patient_id 1
OTHER_PATIENT = ("anne.hathaway@example.com", PASSWORD)  # patient_id 2


def next_monday(weeks_ahead):
    """A Monday in the future, so the date is always valid whenever the tests
    run."""
    today = date.today()
    return today + timedelta(days=(7 - today.weekday()) + 7 * weeks_ahead)


def book(client, url, day, time, doctor_id=1, **extra):
    data = {"doctor_id": doctor_id, "date": day.isoformat(), "time": time,
            "reason": "Test visit", **extra}
    return client.post(url, data=data)


def appointments_for(app, patient_id):
    with app.app_context():
        return repository.list_appointments(patient_id=patient_id)


def test_patient_books_a_free_slot(app, client):
    day = next_monday(10)
    login(client, *PATIENT)
    response = book(client, "/patient/appointments/new", day, "09:00")
    assert (response.status_code == 302
            and response.headers["Location"].endswith("/patient/appointments"))
    assert any(a["date"] == day for a in appointments_for(app, 1))


def test_taken_slot_shows_friendly_error(client):
    day = next_monday(11)
    login(client, *PATIENT)
    book(client, "/patient/appointments/new", day, "10:00")
    response = book(client, "/patient/appointments/new", day, "10:00")  # same doctor, same time
    assert response.status_code == 400
    assert b"That time is already taken" in response.data


def test_past_date_and_weekend_are_rejected(client):
    login(client, *PATIENT)
    past = book(client, "/patient/appointments/new", date(2020, 1, 6), "09:00")
    weekend = book(client, "/patient/appointments/new",
                   next_monday(12) - timedelta(days=1), "09:00")
    assert b"Choose today or a future date." in past.data
    assert b"Monday to Friday" in weekend.data


def test_patient_cannot_book_for_someone_else(app, client):
    day = next_monday(13)
    login(client, *PATIENT)
    book(client, "/patient/appointments/new", day, "11:00",
         patient_id=2)  # tries to book for Anne
    assert any(a["date"] == day for a in appointments_for(app, 1))  # booked for Mark instead
    assert not any(a["date"] == day for a in appointments_for(app, 2))


def test_patient_cannot_cancel_another_patients_appointment(app, client):
    day = next_monday(14)
    login(client, *OTHER_PATIENT)
    book(client, "/patient/appointments/new", day, "09:00")
    annes = next(a for a in appointments_for(app, 2) if a["date"] == day)
    client.post("/logout")
    login(client, *PATIENT)
    response = client.post(
        f"/patient/appointments/{annes['appointment_id']}/cancel")
    assert response.status_code == 404


def test_cancelling_frees_the_slot(app, client):
    day = next_monday(15)
    login(client, *PATIENT)
    book(client, "/patient/appointments/new", day, "14:00")
    appointment = next(a for a in appointments_for(app, 1) if a["date"] == day)
    client.post(f"/patient/appointments/{appointment['appointment_id']}/cancel")
    response = book(client, "/patient/appointments/new", day, "14:00")
    assert response.status_code == 302  # free again


def test_admin_books_for_a_patient(app, client):
    day = next_monday(16)
    login(client, *ADMIN)
    response = book(client, "/admin/appointments/new", day, "15:00",
                    patient_id=2)
    assert response.status_code == 302
    assert any(a["date"] == day for a in appointments_for(app, 2))
    assert client.get("/admin/appointments").status_code == 200


def test_booking_pages_need_the_right_role(client):
    login(client, *PATIENT)
    assert client.get("/admin/appointments/new").status_code == 403