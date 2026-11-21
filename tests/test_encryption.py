"""Field encryption: sensitive columns are unreadable in the database,
but the app still shows them as plain text."""
from conftest import login
from app.crypto import decrypt, encrypt
from app.data import repository
from app.db import get_db

PATIENT = ("mark.hamil@example.com", "demo1234")


def raw_value(app, sql, params):
    """Read one column straight from the database, skipping the repository."""
    with app.app_context():
        with get_db().cursor() as cur:
            cur.execute(sql, params)
            return next(iter(cur.fetchone().values()))


def test_encrypt_round_trip(app):
    with app.app_context():
        token = encrypt("705-555-0199")
        assert token != "705-555-0199"
        assert decrypt(token) == "705-555-0199"
        assert encrypt(None) is None


def test_seed_contact_is_stored_encrypted(app):
    stored = raw_value(app, "SELECT contact FROM patients WHERE patient_id = %s", (1,))
    assert stored.startswith("gAAAAA")
    with app.app_context():
        assert repository.get_patient(1)["contact"] == "8963126784"


def test_seed_diagnosis_is_stored_encrypted(app):
    stored = raw_value(app, "SELECT diagnosis FROM consultations WHERE consultation_id = %s", (1,))
    assert stored.startswith("gAAAAA")
    with app.app_context():
        assert repository.get_consultation_for_appointment(1)["diagnosis"] == "Common Flu"


def test_new_patient_contact_is_encrypted(app):
    with app.app_context():
        patient_id = repository.create_patient({
            "first_name": "Cipher", "last_name": "Encryptiontest",
            "dob": "1990-01-01", "gender": "other", "contact": "705-555-0123",
        })
    stored = raw_value(app, "SELECT contact FROM patients WHERE patient_id = %s", (patient_id,))
    assert stored.startswith("gAAAAA")
    with app.app_context():
        assert repository.get_patient(patient_id)["contact"] == "705-555-0123"


def test_patient_page_shows_plain_diagnosis(client):
    login(client, *PATIENT)
    page = client.get("/patient/prescriptions")
    assert page.status_code == 200
    assert b"Common Flu" in page.data
    assert b"gAAAAA" not in page.data