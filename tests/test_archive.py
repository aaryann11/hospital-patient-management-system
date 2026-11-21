"""Archive, restore and purge, against the real hospital_test database.

hospital_test is rebuilt once per test run, so every test creates its OWN
records instead of changing the demo data other tests rely on."""

from datetime import date, timedelta
from conftest import login
from app.data import repository
from app.db import get_db

ADMIN = ("admin@hms.local", "demo1234")


def as_admin(client):
    login(client, *ADMIN)
    return client


def run_sql(app, sql, params=()):
    """Run one INSERT ... RETURNING for test setup and return the new ID."""
    with app.app_context():
        db = get_db()
        with db.cursor() as cur:
            cur.execute(sql, params)
            new_id = next(iter(cur.fetchone().values()))
            db.commit()
            return new_id


def new_patient(app, first_name):
    return run_sql(
        app,
        """INSERT INTO patients (first_name, last_name, dob, gender, contact)
VALUES (%s, 'Archivetest', '1990-01-01', 'other', '705-555-0000')
RETURNING patient_id""",
        (first_name,),
    )


def book(app, patient_id, days_from_now, status="scheduled"):
    day = date.today() + timedelta(days=days_from_now)
    return run_sql(
        app,
        """INSERT INTO appointments (patient_id, doctor_id, appointment_date,
start_time, end_time, status)
VALUES (%s, 2, %s, '16:30', '17:00', %s) RETURNING appointment_id""",
        (patient_id, day, status),
    )


def get(app, function, *args):
    with app.app_context():
        return function(*args)


def test_archive_hides_patient_and_restore_brings_it_back(app, client):
    patient_id = new_patient(app, "Arlo")
    response = as_admin(client).post(f"/admin/records/patient/{patient_id}/archive")
    assert response.status_code == 302 and response.headers["Location"].endswith("/admin/patients")
    assert patient_id not in [p["patient_id"] for p in get(app, repository.list_patients)]
    assert get(app, repository.get_patient, patient_id)["is_archived"]

    client.post(f"/admin/records/patient/{patient_id}/restore")
    assert patient_id in [p["patient_id"] for p in get(app, repository.list_patients)]


def test_patient_with_upcoming_appointment_cannot_be_archived(app, client):
    patient_id = new_patient(app, "Uma")
    book(app, patient_id, days_from_now=30)
    response = as_admin(client).post(
        f"/admin/records/patient/{patient_id}/archive",
        follow_redirects=True,
    )
    assert b"Cancel their upcoming appointments before archiving." in response.data
    assert not get(app, repository.get_patient, patient_id)["is_archived"]


def test_purge_needs_the_exact_name(app, client):
    patient_id = new_patient(app, "Pia")
    as_admin(client).post(f"/admin/records/patient/{patient_id}/archive")

    wrong = client.post(
        f"/admin/records/patient/{patient_id}/purge",
        data={"confirm_name": "Pia"},
    )
    assert wrong.status_code == 400
    assert get(app, repository.get_patient, patient_id) is not None

    right = client.post(
        f"/admin/records/patient/{patient_id}/purge",
        data={"confirm_name": "Pia Archivetest"},
    )
    assert right.status_code == 302
    assert get(app, repository.get_patient, patient_id) is None


def test_active_records_cannot_be_purged(app, client):
    patient_id = new_patient(app, "Ivy")
    response = as_admin(client).post(
        f"/admin/records/patient/{patient_id}/purge",
        data={"confirm_name": "Ivy Archivetest"},
    )
    assert response.status_code == 404
    assert get(app, repository.get_patient, patient_id) is not None


def test_record_with_history_cannot_be_purged(app, client):
    patient_id = new_patient(app, "Hal")
    book(app, patient_id, days_from_now=-30, status="completed")  # a past visit
    as_admin(client).post(f"/admin/records/patient/{patient_id}/archive")
    response = client.post(
        f"/admin/records/patient/{patient_id}/purge",
        data={"confirm_name": "Hal Archivetest"},
        follow_redirects=True,
    )
    assert b"can&#39;t be deleted" in response.data
    assert get(app, repository.get_patient, patient_id)["is_archived"]  # still there, still archived


def test_archived_doctor_cannot_log_in_until_restored(app, client):
    user_id = run_sql(
        app,
        """INSERT INTO users (role_id, username, email, password_hash)
SELECT role_id, 'archive.doctor', 'archive.doctor@example.com',
(SELECT password_hash FROM users WHERE email = 'admin@hms.local')
FROM roles WHERE role_name = 'doctor' RETURNING user_id""",
    )
    doctor_id = run_sql(
        app,
        """INSERT INTO doctors (dept_id, user_id, first_name, last_name, dob, email,
specialization, license_number)
VALUES (1, %s, 'Archie', 'Vist', '1975-01-01', 'archie@doctors.test',
'Cardiology', 'LIC-ARCH-1') RETURNING doctor_id""",
        (user_id,),
    )
    as_admin(client).post(f"/admin/records/doctor/{doctor_id}/archive")
    client.post("/logout")
    assert login(client, "archive.doctor@example.com", "demo1234").status_code == 401

    as_admin(client).post(f"/admin/records/doctor/{doctor_id}/restore")
    client.post("/logout")
    assert login(client, "archive.doctor@example.com", "demo1234").status_code == 302


def test_unknown_record_type_is_404(client):
    assert as_admin(client).post("/admin/records/users/1/archive").status_code == 404


def test_only_admins_can_archive(client):
    login(client, "mark.hamil@example.com", "demo1234")
    assert client.post("/admin/records/patient/1/archive").status_code == 403

