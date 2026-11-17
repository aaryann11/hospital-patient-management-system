"""User accounts, against the real hospital_test database.

hospital_test is rebuilt once per test run, so every test uses its OWN emails
and creates its OWN doctor or patient to link."""
from conftest import login
from app.data import repository
from app.db import get_db

ADMIN = ("admin@hms.local", "demo1234")
PASSWORD = "s3cure-pass"


def as_admin(client):
    login(client, *ADMIN)
    return client


def new_patient(app, first_name):
    """A patient with no account yet, added straight to the database for the test."""
    with app.app_context():
        db = get_db()
        with db.cursor() as cur:
            cur.execute("""INSERT INTO patients (first_name, last_name, dob, gender, contact)
                           VALUES (%s, 'Test', '1990-01-01', 'female', '705-555-0000')
                           RETURNING patient_id""", (first_name,))
            patient_id = cur.fetchone()["patient_id"]
        db.commit()
    return patient_id


def new_doctor(app, licence):
    with app.app_context():
        db = get_db()
        with db.cursor() as cur:
            cur.execute("""INSERT INTO doctors (dept_id, first_name, last_name, dob, email,
                                                specialization, license_number)
                           VALUES (1, 'Test', 'Doctor', '1980-01-01', %s, 'Cardiology', %s)
                           RETURNING doctor_id""", (f"{licence}@doctors.test", licence))
            doctor_id = cur.fetchone()["doctor_id"]
        db.commit()
    return doctor_id


def create(client, **fields):
    data = {"password": PASSWORD, "confirm_password": PASSWORD, **fields}
    return client.post("/admin/users/new", data=data)


def test_admin_creates_patient_account_that_can_log_in(app, client):
    patient_id = new_patient(app, "Petra")
    response = create(as_admin(client), email="petra@example.com",
                      role="patient", patient_id=patient_id)
    assert response.status_code == 302

    client.post("/logout")
    response = login(client, "petra@example.com", PASSWORD)
    assert response.headers["Location"].endswith("/patient/")
    with app.app_context():
        assert repository.get_user_by_email("petra@example.com")["patient_id"] == patient_id


def test_admin_creates_doctor_account(app, client):
    doctor_id = new_doctor(app, "LIC-ACCT-1")
    response = create(as_admin(client), email="new.doctor@example.com",
                      role="doctor", doctor_id=doctor_id)
    assert response.status_code == 302
    with app.app_context():
        assert repository.get_user_by_email("new.doctor@example.com")["doctor_id"] == doctor_id


def test_admin_creates_admin_account(client):
    assert create(as_admin(client), email="second.admin@example.com",
                  role="admin").status_code == 302
    client.post("/logout")
    assert login(client, "second.admin@example.com",
                 PASSWORD).headers["Location"].endswith("/admin/")


def test_duplicate_email_shows_message(client):
    response = create(as_admin(client), email="admin@hms.local", role="admin")
    assert response.status_code == 400
    assert b"An account with this email already exists." in response.data


def test_doctor_who_already_has_an_account_cannot_be_linked_again(client):
    response = create(as_admin(client), email="another@example.com",
                      role="doctor", doctor_id=1)  # John Smith
    assert response.status_code == 400
    assert b"Choose the doctor this account belongs to." in response.data


def test_password_rules(client):
    response = as_admin(client).post("/admin/users/new", data={
        "email": "short@example.com", "role": "admin", "password": "abc",
        "confirm_password": "abd"})
    assert response.status_code == 400
    assert b"Password must be at least 8 characters." in response.data
    assert b"Passwords don&#39;t match." in response.data


def test_disabled_account_cannot_log_in_until_enabled(app, client):
    patient_id = new_patient(app, "Dana")
    create(as_admin(client), email="dana@example.com", role="patient", patient_id=patient_id)
    with app.app_context():
        user_id = repository.get_user_by_email("dana@example.com")["user_id"]

    client.post(f"/admin/users/{user_id}/active", data={"active": "0"})
    client.post("/logout")
    assert login(client, "dana@example.com", PASSWORD).status_code == 401

    as_admin(client).post(f"/admin/users/{user_id}/active", data={"active": "1"})
    client.post("/logout")
    assert login(client, "dana@example.com", PASSWORD).status_code == 302


def test_admin_cannot_disable_own_account(app, client):
    as_admin(client).post("/admin/users/1/active", data={"active": "0"},
                          follow_redirects=True)
    with app.app_context():
        assert repository.get_user_by_id(1)["is_active"] is True
