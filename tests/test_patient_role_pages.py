from copy import deepcopy
from datetime import date, datetime, time
from unittest.mock import Mock
from urllib.parse import urlparse

import pytest

from app.data import repository


PATIENT_PATHS = (
    "/patient/",
    "/patient/appointments",
    "/patient/prescriptions",
    "/patient/prescriptions/301",
    "/patient/history",
)


@pytest.fixture
def patient_data(monkeypatch):
    patients = {
        201: {"patient_id": 201, "first_name": "Patient", "last_name": "Alpha", "is_archived": False},
        202: {"patient_id": 202, "first_name": "Patient", "last_name": "Beta", "is_archived": False},
        203: {"patient_id": 203, "first_name": "Archived", "last_name": "Patient", "is_archived": True},
    }
    appointments = [
        {"appointment_id": 101, "patient_id": 201, "date": date(2030, 1, 10), "time": time(9, 0),
         "doctor_name": "Dr. Alpha", "department_name": "Department Alpha"},
        {"appointment_id": 102, "patient_id": 202, "date": date(2030, 2, 20), "time": time(10, 0),
         "doctor_name": "Dr. Beta", "department_name": "Department Beta"},
    ]
    prescriptions = {
        301: {"prescription_id": 301, "patient_id": 201, "issued_at": datetime(2030, 1, 10),
              "doctor_name": "Dr. Alpha", "diagnosis": "Diagnosis Alpha", "items": []},
        302: {"prescription_id": 302, "patient_id": 202, "issued_at": datetime(2030, 2, 20),
              "doctor_name": "Dr. Beta", "diagnosis": "Diagnosis Beta", "items": []},
    }

    def list_appointments(doctor_id=None, patient_id=None):
        return deepcopy([item for item in appointments if patient_id is None or item["patient_id"] == patient_id])

    def list_prescriptions(patient_id):
        return deepcopy([item for item in prescriptions.values() if item["patient_id"] == patient_id])

    def patient_history(patient_id):
        return [{"appointment": deepcopy(item), "consultation": {"diagnosis": f"Diagnosis {'Alpha' if patient_id == 201 else 'Beta'}"},
                 "prescription": None} for item in appointments if item["patient_id"] == patient_id]

    appointment_lookup = Mock(side_effect=list_appointments)
    prescriptions_lookup = Mock(side_effect=list_prescriptions)
    prescription_lookup = Mock(side_effect=lambda identifier: deepcopy(prescriptions.get(identifier)))
    history_lookup = Mock(side_effect=patient_history)
    monkeypatch.setattr(repository, "get_patient", lambda identifier: deepcopy(patients.get(identifier)))
    monkeypatch.setattr(repository, "list_appointments", appointment_lookup)
    monkeypatch.setattr(repository, "list_prescriptions_for_patient", prescriptions_lookup)
    monkeypatch.setattr(repository, "get_prescription", prescription_lookup)
    monkeypatch.setattr(repository, "get_patient_history", history_lookup)
    return {"appointments": appointment_lookup, "prescriptions": prescriptions_lookup,
            "prescription": prescription_lookup, "history": history_lookup}


@pytest.fixture
def patient_session(client, monkeypatch):
    def sign_in(role="patient", patient_id=201):
        user = {"user_id": 801, "role": role, "display_name": "Synthetic User", "patient_id": patient_id, "is_active": True}
        monkeypatch.setattr(repository, "get_user_by_id", lambda identifier: deepcopy(user) if identifier == user["user_id"] else None)
        with client.session_transaction() as session:
            session["user_id"] = user["user_id"]
        return client
    return sign_in


@pytest.mark.parametrize("path,lookup", [
    ("/patient/", "appointments"),
    ("/patient/appointments", "appointments"),
    ("/patient/prescriptions", "prescriptions"),
    ("/patient/history", "history"),
])
@pytest.mark.parametrize("patient_id,own_name,other_name", [
    (201, "Patient Alpha", "Patient Beta"), (202, "Patient Beta", "Patient Alpha"),
])
def test_pages_query_and_render_only_current_patient(patient_session, patient_data, path, lookup, patient_id, own_name, other_name):
    response = patient_session(patient_id=patient_id).get(path)
    body = response.get_data(as_text=True)
    assert response.status_code == 200
    assert own_name in body
    assert other_name not in body
    if lookup == "appointments":
        patient_data[lookup].assert_called_once_with(patient_id=patient_id)
    else:
        patient_data[lookup].assert_called_once_with(patient_id)
    if path == "/patient/history" or path == "/patient/prescriptions":
        assert ("Diagnosis Alpha" if patient_id == 201 else "Diagnosis Beta") in body
        assert ("Diagnosis Beta" if patient_id == 201 else "Diagnosis Alpha") not in body
    if lookup == "appointments":
        assert ("Jan 10, 2030" if patient_id == 201 else "Feb 20, 2030") in body
        assert ("Feb 20, 2030" if patient_id == 201 else "Jan 10, 2030") not in body


@pytest.mark.parametrize("patient_id,prescription_id,diagnosis", [(201, 301, "Diagnosis Alpha"), (202, 302, "Diagnosis Beta")])
def test_owned_prescription_detail(patient_session, patient_data, patient_id, prescription_id, diagnosis):
    response = patient_session(patient_id=patient_id).get(f"/patient/prescriptions/{prescription_id}")
    assert response.status_code == 200
    assert diagnosis.encode() in response.data
    patient_data["prescription"].assert_called_once_with(prescription_id)


@pytest.mark.parametrize("patient_id,prescription_id,other_diagnosis", [(201, 302, "Diagnosis Beta"), (202, 301, "Diagnosis Alpha")])
def test_cross_patient_prescription_returns_404_without_rendering(patient_session, patient_data, patient_id, prescription_id, other_diagnosis):
    response = patient_session(patient_id=patient_id).get(f"/patient/prescriptions/{prescription_id}")
    assert response.status_code == 404
    assert other_diagnosis.encode() not in response.data
    patient_data["prescription"].assert_called_once_with(prescription_id)


def test_missing_prescription_returns_404(patient_session, patient_data):
    assert patient_session().get("/patient/prescriptions/999").status_code == 404


@pytest.mark.parametrize("patient_id", [None, 0, True, 999, 203])
@pytest.mark.parametrize("path,expected_status", [
    ("/patient/", 200), ("/patient/appointments", 200), ("/patient/prescriptions", 200),
    ("/patient/prescriptions/301", 404), ("/patient/history", 404),
])
def test_invalid_or_archived_profile_never_queries_sensitive_records(patient_session, patient_data, patient_id, path, expected_status):
    response = patient_session(patient_id=patient_id).get(path)
    assert response.status_code == expected_status
    for lookup in patient_data.values():
        lookup.assert_not_called()
    assert b"Diagnosis Alpha" not in response.data
    assert b"Diagnosis Beta" not in response.data


@pytest.mark.parametrize("path,lookup,message", [
    ("/patient/", "appointments", b"You have no appointments currently scheduled."),
    ("/patient/appointments", "appointments", b"You have no appointments currently scheduled."),
    ("/patient/prescriptions", "prescriptions", b"No prescriptions are currently available."),
    ("/patient/history", "history", b"No visit history is available"),
])
def test_empty_lists_render_safely(patient_session, patient_data, path, lookup, message):
    patient_data[lookup].side_effect = None
    patient_data[lookup].return_value = []
    response = patient_session().get(path)
    assert response.status_code == 200
    assert message in response.data


@pytest.mark.parametrize("path", PATIENT_PATHS)
@pytest.mark.parametrize("role", ["admin", "doctor"])
def test_patient_routes_reject_other_roles(patient_session, patient_data, path, role):
    assert patient_session(role=role).get(path).status_code == 403
    for lookup in patient_data.values():
        lookup.assert_not_called()


@pytest.mark.parametrize("path", PATIENT_PATHS)
def test_patient_routes_redirect_anonymous_users(client, patient_data, path):
    response = client.get(path)
    assert response.status_code == 302
    assert urlparse(response.headers["Location"]).path == "/login"
    for lookup in patient_data.values():
        lookup.assert_not_called()