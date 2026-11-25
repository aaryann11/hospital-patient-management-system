from copy import deepcopy
from datetime import date, time
from unittest.mock import Mock
from urllib.parse import urlparse

import pytest

from app.data import repository


DOCTOR_PATHS = (
    "/doctor/",
    "/doctor/appointments",
    "/doctor/appointments/101/consultation",
    "/doctor/patients/201/history",
)


@pytest.fixture
def doctor_data(monkeypatch):
    appointments = [
        {"appointment_id": 101, "doctor_id": 11, "patient_id": 201, "date": date(2030, 1, 10),
         "time": time(9, 0), "patient_name": "Patient Alpha", "doctor_name": "Dr. Alpha",
         "department_name": "Department Alpha"},
        {"appointment_id": 102, "doctor_id": 12, "patient_id": 202, "date": date(2030, 2, 20),
         "time": time(10, 0), "patient_name": "Patient Beta", "doctor_name": "Dr. Beta",
         "department_name": "Department Beta"},
    ]
    patients = {
        201: {"patient_id": 201, "first_name": "Patient", "last_name": "Alpha", "is_archived": False},
        202: {"patient_id": 202, "first_name": "Patient", "last_name": "Beta", "is_archived": False},
    }
    doctors = {11: {"doctor_id": 11}, 12: {"doctor_id": 12}}

    def list_appointments(doctor_id=None, patient_id=None):
        return deepcopy([appointment for appointment in appointments
                         if (doctor_id is None or appointment["doctor_id"] == doctor_id)
                         and (patient_id is None or appointment["patient_id"] == patient_id)])

    def get_appointment(identifier):
        return next((deepcopy(item) for item in appointments if item["appointment_id"] == identifier), None)

    consultation_lookup = Mock(return_value={"symptoms": "Synthetic symptom", "diagnosis": "Synthetic diagnosis"})
    history_lookup = Mock(side_effect=lambda patient_id: [{
        "appointment": deepcopy(next(item for item in appointments if item["patient_id"] == patient_id)),
        "consultation": None,
        "prescription": None,
    }])
    appointment_lookup = Mock(side_effect=get_appointment)
    list_lookup = Mock(side_effect=list_appointments)
    monkeypatch.setattr(repository, "list_appointments", list_lookup)
    monkeypatch.setattr(repository, "get_appointment", appointment_lookup)
    monkeypatch.setattr(repository, "get_doctor", lambda identifier: deepcopy(doctors.get(identifier)))
    monkeypatch.setattr(repository, "get_patient", lambda identifier: deepcopy(patients.get(identifier)))
    monkeypatch.setattr(repository, "get_consultation_for_appointment", consultation_lookup)
    monkeypatch.setattr(repository, "get_patient_history", history_lookup)
    return {"appointments": list_lookup, "appointment": appointment_lookup,
            "consultation": consultation_lookup, "history": history_lookup}


@pytest.fixture
def doctor_session(client, monkeypatch):
    def sign_in(role="doctor", doctor_id=11):
        user = {"user_id": 801, "role": role, "display_name": "Dr. Synthetic", "doctor_id": doctor_id, "is_active": True}
        monkeypatch.setattr(repository, "get_user_by_id", lambda identifier: deepcopy(user) if identifier == user["user_id"] else None)
        with client.session_transaction() as session:
            session["user_id"] = user["user_id"]
        return client
    return sign_in


@pytest.mark.parametrize("path", ["/doctor/", "/doctor/appointments"])
@pytest.mark.parametrize("doctor_id,own_name,other_name", [
    (11, "Patient Alpha", "Patient Beta"), (12, "Patient Beta", "Patient Alpha"),
])
def test_doctor_only_sees_assigned_appointments(doctor_session, doctor_data, path, doctor_id, own_name, other_name):
    response = doctor_session(doctor_id=doctor_id).get(path)
    assert response.status_code == 200
    assert own_name.encode() in response.data
    assert other_name.encode() not in response.data
    doctor_data["appointments"].assert_called_once_with(doctor_id=doctor_id)


@pytest.mark.parametrize("status,label", [
    ("scheduled", "Scheduled"), ("cancelled", "Cancelled"),
    ("completed", "Completed"), ("no_show", "Missed"),
])
def test_appointment_status_is_visible(doctor_session, doctor_data, status, label):
    appointment = {
        "appointment_id": 101, "doctor_id": 11, "patient_id": 201,
        "date": date.today(), "time": time(9, 0), "patient_name": "Patient Alpha",
        "department_name": "Department Alpha", "status": status,
    }
    doctor_data["appointments"].side_effect = None
    doctor_data["appointments"].return_value = [appointment]
    response = doctor_session().get("/doctor/appointments")
    assert response.status_code == 200
    assert b"<th scope=\"col\">Status</th>" in response.data
    assert label.encode() in response.data
    assert b"/doctor/appointments/101/consultation" in response.data


@pytest.mark.parametrize("status", ["cancelled", "no_show"])
def test_cancelled_and_missed_consultations_are_not_editable(doctor_session, doctor_data, monkeypatch, status):
    appointment = {
        "appointment_id": 101, "doctor_id": 11, "patient_id": 201,
        "date": date.today(), "time": time(9, 0), "patient_name": "Patient Alpha",
        "department_name": "Department Alpha", "status": status,
    }
    doctor_data["appointment"].side_effect = None
    doctor_data["appointment"].return_value = appointment
    doctor_data["consultation"].return_value = None
    save = Mock()
    monkeypatch.setattr(repository, "save_consultation", save)
    client = doctor_session()
    page = client.get("/doctor/appointments/101/consultation")
    assert page.status_code == 200
    assert b"Save consultation" not in page.data
    assert client.post("/doctor/appointments/101/consultation", data={"diagnosis": "Test"}).status_code == 302
    save.assert_not_called()

    doctor_data["consultation"].return_value = {"diagnosis": "Previous diagnosis"}
    page = client.get("/doctor/appointments/101/consultation")
    assert b"Previous diagnosis" in page.data
    assert b"Save consultation" not in page.data


def test_owned_consultation_is_rendered_after_appointment_lookup(doctor_session, doctor_data):
    response = doctor_session().get("/doctor/appointments/101/consultation")
    assert response.status_code == 200
    assert b"Synthetic diagnosis" in response.data
    doctor_data["appointment"].assert_called_once_with(101)
    doctor_data["consultation"].assert_called_once_with(101)


@pytest.mark.parametrize("doctor_id,appointment_id", [(11, 102), (12, 101)])
def test_cross_doctor_consultation_returns_404_before_lookup(doctor_session, doctor_data, doctor_id, appointment_id):
    response = doctor_session(doctor_id=doctor_id).get(f"/doctor/appointments/{appointment_id}/consultation")
    assert response.status_code == 404
    doctor_data["consultation"].assert_not_called()


def test_missing_consultation_appointment_returns_404_without_lookup(doctor_session, doctor_data):
    assert doctor_session().get("/doctor/appointments/999/consultation").status_code == 404
    doctor_data["consultation"].assert_not_called()


def test_missing_consultation_displays_empty_state(doctor_session, doctor_data):
    doctor_data["consultation"].return_value = None
    response = doctor_session().get("/doctor/appointments/101/consultation")
    assert response.status_code == 200
    assert b"No consultation recorded yet." in response.data


@pytest.mark.parametrize("doctor_id,patient_id", [(11, 202), (12, 201)])
def test_unrelated_patient_history_is_denied_before_lookup(doctor_session, doctor_data, doctor_id, patient_id):
    response = doctor_session(doctor_id=doctor_id).get(f"/doctor/patients/{patient_id}/history")
    assert response.status_code == 404
    doctor_data["history"].assert_not_called()


def test_associated_patient_history_and_empty_history(doctor_session, doctor_data):
    client = doctor_session()
    response = client.get("/doctor/patients/201/history")
    assert response.status_code == 200
    assert b"Patient Alpha" in response.data
    assert b"No consultation recorded for this visit." in response.data
    assert b"No prescription recorded for this visit." in response.data
    doctor_data["history"].assert_called_once_with(201)
    doctor_data["history"].reset_mock()
    doctor_data["history"].side_effect = None
    doctor_data["history"].return_value = []
    response = client.get("/doctor/patients/201/history")
    assert response.status_code == 200
    assert b"No visit history is available" in response.data


def test_missing_patient_returns_404_before_history_lookup(doctor_session, doctor_data):
    assert doctor_session().get("/doctor/patients/999/history").status_code == 404
    doctor_data["history"].assert_not_called()


@pytest.mark.parametrize("doctor_id", [None, 0, True, 999])
@pytest.mark.parametrize("path", ["/doctor/appointments/101/consultation", "/doctor/patients/201/history"])
def test_invalid_doctor_association_blocks_sensitive_lookups(doctor_session, doctor_data, doctor_id, path):
    assert doctor_session(doctor_id=doctor_id).get(path).status_code == 403
    doctor_data["appointment"].assert_not_called()
    doctor_data["consultation"].assert_not_called()
    doctor_data["history"].assert_not_called()


@pytest.mark.parametrize("path", ["/doctor/", "/doctor/appointments"])
def test_missing_doctor_id_never_queries_appointments(doctor_session, doctor_data, path):
    response = doctor_session(doctor_id=None).get(path)
    assert response.status_code == 200
    assert b"No doctor" in response.data
    doctor_data["appointments"].assert_not_called()


@pytest.mark.parametrize("path", ["/doctor/", "/doctor/appointments"])
def test_empty_appointments_render_safely(doctor_session, doctor_data, path):
    doctor_data["appointments"].side_effect = None
    doctor_data["appointments"].return_value = []
    response = doctor_session().get(path)
    assert response.status_code == 200
    assert b"No appointments are currently assigned" in response.data


@pytest.mark.parametrize("path", DOCTOR_PATHS)
@pytest.mark.parametrize("role", ["admin", "patient"])
def test_doctor_routes_reject_other_roles(doctor_session, doctor_data, path, role):
    assert doctor_session(role=role).get(path).status_code == 403
    doctor_data["consultation"].assert_not_called()
    doctor_data["history"].assert_not_called()


@pytest.mark.parametrize("path", DOCTOR_PATHS)
def test_doctor_routes_redirect_anonymous_users(client, doctor_data, path):
    response = client.get(path)
    assert response.status_code == 302
    assert urlparse(response.headers["Location"]).path == "/login"
    doctor_data["consultation"].assert_not_called()
    doctor_data["history"].assert_not_called()