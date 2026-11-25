"""User accounts, against the real hospital_test database.

hospital_test is rebuilt once per test run, so every test uses its OWN emails
and creates its OWN doctor or patient to link."""
from uuid import uuid4

import pytest
import psycopg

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


@pytest.mark.parametrize("role", ["doctor", "patient"])
@pytest.mark.parametrize("initially_active", [True, False])
def test_archived_profile_blocks_activation_and_preserves_account_state(app, client, role, initially_active):
    suffix = uuid4().hex
    email = f"archive-{suffix}@example.invalid"
    profile_id = new_doctor(app, f"LIC-{suffix}") if role == "doctor" else new_patient(app, f"Patient{suffix}")
    admin = as_admin(client)
    assert create(admin, email=email, role=role, **{f"{role}_id": profile_id}).status_code == 302
    with app.app_context():
        user_id = repository.get_user_by_email(email)["user_id"]

    owner = app.test_client()
    assert login(owner, email, PASSWORD).status_code == 302
    if not initially_active:
        assert admin.post(f"/admin/users/{user_id}/active", data={"active": "0"}).status_code == 302

    assert admin.post(f"/admin/records/{role}/{profile_id}/archive").status_code == 302
    assert owner.get(f"/{role}/").status_code == 302
    assert login(owner, email, PASSWORD).status_code == 401
    activation = admin.post(f"/admin/users/{user_id}/active", data={"active": "1"}, follow_redirects=True)
    assert b"Restore or link an active profile before enabling its account." in activation.data
    with app.app_context():
        archived_user = repository.get_user_by_id(user_id)
        assert archived_user["profile_archived"] is True
        assert archived_user["is_active"] is initially_active

    assert admin.post(f"/admin/records/{role}/{profile_id}/restore").status_code == 302
    with app.app_context():
        restored_user = repository.get_user_by_id(user_id)
        assert restored_user["profile_archived"] is False
        assert restored_user["is_active"] is initially_active
    assert login(owner, email, PASSWORD).status_code == (302 if initially_active else 401)


def _linked_test_account(app, client, role):
    suffix = uuid4().hex
    email = f"missing-{suffix}@example.invalid"
    first_name = f"Patient{suffix}"
    profile_id = new_doctor(app, f"LIC-{suffix}") if role == "doctor" else new_patient(app, first_name)
    admin = as_admin(client)
    assert create(admin, email=email, role=role, **{f"{role}_id": profile_id}).status_code == 302
    with app.app_context():
        user_id = repository.get_user_by_email(email)["user_id"]
    owner = app.test_client()
    assert login(owner, email, PASSWORD).status_code == 302
    name = "Dr. Test Doctor" if role == "doctor" else f"{first_name} Test"
    return admin, owner, profile_id, user_id, email, name


@pytest.mark.parametrize("role", ["doctor", "patient"])
def test_purged_profile_blocks_login_session_and_reactivation(app, client, role):
    admin, owner, profile_id, user_id, email, name = _linked_test_account(app, client, role)
    assert admin.post(f"/admin/records/{role}/{profile_id}/archive").status_code == 302
    assert admin.post(
        f"/admin/records/{role}/{profile_id}/purge", data={"confirm_name": name}
    ).status_code == 302

    with app.app_context():
        user = repository.get_user_by_id(user_id)
        assert user is not None
        assert user[f"{role}_id"] is None
        assert user["profile_unavailable"] is True

    assert owner.get(f"/{role}/").status_code == 302
    assert login(owner, email, PASSWORD).status_code == 401
    activation = admin.post(f"/admin/users/{user_id}/active", data={"active": "1"}, follow_redirects=True)
    assert b"Restore or link an active profile before enabling its account." in activation.data


@pytest.mark.parametrize("role", ["doctor", "patient"])
def test_inactive_profile_blocks_login_session_and_reactivation(app, client, role):
    admin, owner, profile_id, user_id, email, _ = _linked_test_account(app, client, role)
    statements = {
        "doctor": "UPDATE doctors SET is_active = FALSE WHERE doctor_id = %s",
        "patient": "UPDATE patients SET is_active = FALSE WHERE patient_id = %s",
    }
    with app.app_context():
        db = get_db()
        db.execute(statements[role], (profile_id,))
        db.commit()
        assert repository.get_user_by_id(user_id)["profile_unavailable"] is True

    assert owner.get(f"/{role}/").status_code == 302
    assert login(owner, email, PASSWORD).status_code == 401
    activation = admin.post(f"/admin/users/{user_id}/active", data={"active": "1"}, follow_redirects=True)
    assert b"Restore or link an active profile before enabling its account." in activation.data


@pytest.mark.parametrize("role", ["doctor", "patient"])
def test_linked_profile_foreign_key_prevents_user_deletion(app, client, role):
    _, _, profile_id, user_id, _, _ = _linked_test_account(app, client, role)
    with app.app_context():
        db = get_db()
        with pytest.raises(psycopg.errors.ForeignKeyViolation):
            db.execute("DELETE FROM users WHERE user_id = %s", (user_id,))
        db.rollback()
        assert repository.get_user_by_id(user_id) is not None
        assert getattr(repository, f"get_{role}")(profile_id) is not None


@pytest.mark.parametrize("role", ["doctor", "patient"])
def test_profile_with_appointment_cannot_be_purged(app, client, role):
    admin, _, profile_id, user_id, _, name = _linked_test_account(app, client, role)
    suffix = uuid4().hex
    doctor_id = profile_id if role == "doctor" else new_doctor(app, f"LIC-{suffix}")
    patient_id = profile_id if role == "patient" else new_patient(app, f"Patient{suffix}")
    with app.app_context():
        db = get_db()
        db.execute(
            """INSERT INTO appointments (doctor_id, patient_id, appointment_date, start_time, end_time, status)
               VALUES (%s, %s, %s, %s, %s, %s)""",
            (doctor_id, patient_id, "2000-01-03", "09:00", "09:30", "completed"),
        )
        db.commit()

    assert admin.post(f"/admin/records/{role}/{profile_id}/archive").status_code == 302
    response = admin.post(
        f"/admin/records/{role}/{profile_id}/purge", data={"confirm_name": name}, follow_redirects=True
    )
    assert b"This record is still linked to other records" in response.data
    with app.app_context():
        assert getattr(repository, f"get_{role}")(profile_id)["is_archived"] is True
        assert repository.get_user_by_id(user_id)["profile_unavailable"] is True
