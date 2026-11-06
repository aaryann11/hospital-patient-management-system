import pytest
from conftest import login

PASSWORD = "demo1234"
ADMIN = ("admin@hms.local", PASSWORD)
DOCTOR = ("john.smith@gmail.com", PASSWORD)
OTHER_DOCTOR = ("karen.doe@gmail.com", PASSWORD)
PATIENT = ("mark.hamil@example.com", PASSWORD)
OTHER_PATIENT = ("anne.hathaway@example.com", PASSWORD)

DASHBOARDS = {"admin": "/admin/", "doctor": "/doctor/", "patient": "/patient/"}
USERS = {"admin": ADMIN, "doctor": DOCTOR, "patient": PATIENT}


def test_logged_out_user_is_sent_to_login(client):
    response = client.get("/doctor/")
    assert response.status_code == 302   # 302 = redirect
    assert "/login" in response.headers["Location"]


def test_wrong_password_is_rejected(client):
    response = login(client, DOCTOR[0], "wrong")
    assert response.status_code == 401
    assert b"Invalid email or password" in response.data


@pytest.mark.parametrize("role", DASHBOARDS)
def test_login_lands_on_own_dashboard(client, role):
    response = login(client, *USERS[role])
    assert response.headers["Location"] == DASHBOARDS[role]


@pytest.mark.parametrize("role", DASHBOARDS)
def test_role_pages_allow_own_role_and_block_others(client, role):
    login(client, *USERS[role])
    for other_role, url in DASHBOARDS.items():
        expected = 200 if other_role == role else 403
        assert client.get(url).status_code == expected, f"{role} on {url}"


def test_patient_cannot_open_admin(client):
    login(client, *PATIENT)   # * unpacks (email, password)
    assert client.get("/admin/").status_code == 403


def test_logout_only_accepts_post(client):
    login(client, *DOCTOR)
    assert client.get("/logout").status_code == 405       # GET not allowed
    client.post("/logout")
    assert client.get("/doctor/").status_code == 302      # logged out -> back to login



@pytest.mark.skip(reason="needs feature/role-pages")
def test_doctor_cannot_open_another_doctors_appointment(client):
    login(client, *OTHER_DOCTOR)                           # Karen Doe = doctor 2
    assert client.get("/doctor/appointments/1/consultation").status_code == 403   # appointment 1 is John Smith's


@pytest.mark.skip(reason="needs feature/role-pages")
def test_patient_cannot_open_another_patients_prescription(client):
    login(client, *OTHER_PATIENT)                          # Anne Hathaway = patient 2
    assert client.get("/patient/prescriptions/1").status_code == 404   # prescription 1 is Mark's