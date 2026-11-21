from copy import deepcopy
from datetime import date
from html.parser import HTMLParser
from urllib.parse import urlparse

import pytest

from app.data import repository


ADMIN_PATHS = (
    "/admin/",
    "/admin/departments",
    "/admin/doctors",
    "/admin/patients",
    "/admin/users",
    "/admin/archive",
    "/admin/departments/new",
    "/admin/departments/11/edit",
    "/admin/doctors/new",
    "/admin/doctors/21/edit",
    "/admin/patients/new",
    "/admin/patients/31/edit",
)


class FormFields(HTMLParser):
    def __init__(self):
        super().__init__()
        self.inputs = {}
        self.options = []
        self.buttons = []

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag == "input" and "name" in attributes:
            self.inputs[attributes["name"]] = attributes
        elif tag == "option":
            self.options.append(attributes)
        elif tag == "button":
            self.buttons.append(attributes)


@pytest.fixture
def admin_records(monkeypatch):
    records = {
        "departments": [
            {"department_id": 11, "department_name": "Test Cardiology", "extension": "101", "is_archived": False},
            {"department_id": 12, "department_name": "Archived Department", "extension": "102", "is_archived": True},
        ],
        "doctors": [
            {"doctor_id": 21, "first_name": "Avery", "last_name": "Test", "department_id": 11,
             "specialization": "Cardiology", "email": "doctor@example.invalid", "dob": date(1980, 1, 2),
             "license_number": "TEST-21", "is_archived": False},
            {"doctor_id": 22, "first_name": "Archived", "last_name": "Doctor", "department_id": 12,
             "specialization": "Testing", "email": "archived@example.invalid", "is_archived": True},
        ],
        "patients": [
            {"patient_id": 31, "first_name": "Morgan", "last_name": "Test", "dob": date(1980, 3, 5),
             "gender": "other", "contact": "5550001234", "is_archived": False},
            {"patient_id": 32, "first_name": "Archived", "last_name": "Patient", "dob": date(1970, 1, 1),
             "gender": "F", "contact": "5550009999", "is_archived": True},
        ],
        "users": [{"user_id": 41, "display_name": "Test Account", "role": "patient", "is_active": True}],
    }

    def list_records(kind, include_archived=False):
        return [deepcopy(record) for record in records[kind] if include_archived or not record["is_archived"]]

    def get_record(kind, key, identifier):
        return next((deepcopy(record) for record in records[kind] if record[key] == identifier), None)

    for kind, singular in (("departments", "department"), ("doctors", "doctor"), ("patients", "patient")):
        monkeypatch.setattr(repository, f"list_{kind}", lambda include_archived=False, kind=kind: list_records(kind, include_archived))
        monkeypatch.setattr(repository, f"get_{singular}", lambda identifier, kind=kind, key=f"{singular}_id": get_record(kind, key, identifier))
    monkeypatch.setattr(repository, "list_users", lambda: deepcopy(records["users"]))
    return records


@pytest.fixture
def session_as(client, monkeypatch):
    def set_role(role):
        user = {"user_id": 801, "role": role, "display_name": "Test User", "is_active": True}
        monkeypatch.setattr(repository, "get_user_by_id", lambda identifier: deepcopy(user) if identifier == user["user_id"] else None)
        with client.session_transaction() as session:
            session["user_id"] = user["user_id"]
        return client
    return set_role


@pytest.mark.parametrize("path,expected", [
    ("/admin/", "Admin dashboard"),
    ("/admin/departments", "Test Cardiology"),
    ("/admin/doctors", "Avery Test"),
    ("/admin/patients", "Morgan Test"),
    ("/admin/users", "Test Account"),
    ("/admin/archive", "Archived Department"),
])
def test_admin_pages_render_expected_records(session_as, admin_records, path, expected):
    response = session_as("admin").get(path)
    assert response.status_code == 200
    assert expected.encode() in response.data


def test_archive_shows_only_archived_records(session_as, admin_records):
    response = session_as("admin").get("/admin/archive")
    assert response.status_code == 200
    for value in (b"Archived Department", b"Archived Doctor", b"Archived Patient"):
        assert value in response.data
    for value in (b"Test Cardiology", b"Avery Test", b"Morgan Test"):
        assert value not in response.data


@pytest.mark.parametrize("path,edit_url", [
    ("/admin/departments", "/admin/departments/11/edit"),
    ("/admin/doctors", "/admin/doctors/21/edit"),
    ("/admin/patients", "/admin/patients/31/edit"),
])
def test_listing_links_to_create_and_edit(session_as, admin_records, path, edit_url):
    response = session_as("admin").get(path)
    assert response.status_code == 200
    assert f'href="{path}/new"'.encode() in response.data
    assert f'href="{edit_url}"'.encode() in response.data


@pytest.mark.parametrize("path", [
    "/admin/departments/new", "/admin/doctors/new", "/admin/patients/new",
])
def test_create_forms_are_ready_to_save(session_as, admin_records, path):
    response = session_as("admin").get(path)
    assert response.status_code == 200
    assert b"Saving is not available yet" not in response.data
    fields = FormFields()
    fields.feed(response.get_data(as_text=True))
    assert "csrf_token" in fields.inputs
    assert any("disabled" not in button for button in fields.buttons if button.get("type") == "submit")


@pytest.mark.parametrize("path,values", [
    ("/admin/departments/11/edit", {"department_name": "Test Cardiology", "extension": "101"}),
    ("/admin/doctors/21/edit", {"first_name": "Avery", "last_name": "Test", "specialization": "Cardiology", "email": "doctor@example.invalid", "dob": "1980-01-02", "license_number": "TEST-21"}),
    ("/admin/patients/31/edit", {"first_name": "Morgan", "last_name": "Test", "dob": "1980-03-05", "contact": "5550001234"}),
])
def test_edit_forms_prefill_existing_records(session_as, admin_records, path, values):
    response = session_as("admin").get(path)
    assert response.status_code == 200
    fields = FormFields()
    fields.feed(response.get_data(as_text=True))
    for name, value in values.items():
        assert fields.inputs[name]["value"] == value
    assert "disabled" not in fields.inputs[next(iter(values))]
    if path == "/admin/doctors/21/edit":
        assert any(option.get("value") == "11" and "selected" in option for option in fields.options)
    if path == "/admin/patients/31/edit":
        assert any(option.get("value") == "other" and "selected" in option for option in fields.options)


@pytest.mark.parametrize("path", [
    "/admin/departments/999/edit", "/admin/departments/12/edit",
    "/admin/doctors/999/edit", "/admin/doctors/22/edit",
    "/admin/patients/999/edit", "/admin/patients/32/edit",
])
def test_missing_or_archived_records_return_404(session_as, admin_records, path):
    assert session_as("admin").get(path).status_code == 404


@pytest.mark.parametrize("path", ADMIN_PATHS)
@pytest.mark.parametrize("role", ["doctor", "patient"])
def test_admin_routes_reject_other_roles(session_as, admin_records, path, role):
    assert session_as(role).get(path).status_code == 403


@pytest.mark.parametrize("path", ADMIN_PATHS)
def test_admin_routes_redirect_anonymous_users(client, admin_records, path):
    response = client.get(path)
    assert response.status_code == 302
    assert urlparse(response.headers["Location"]).path == "/login"


@pytest.mark.parametrize("path", [
    "/admin/departments/new", "/admin/departments/11/edit",
    "/admin/doctors/new", "/admin/doctors/21/edit",
    "/admin/patients/new", "/admin/patients/31/edit",
])
def test_invalid_posts_show_errors_and_do_not_change_records(app, session_as, admin_records, path):
    app.config["WTF_CSRF_ENABLED"] = False
    original = deepcopy(admin_records)
    client = session_as("admin")
    assert client.get(path).status_code == 200
    response = client.post(path, data={"first_name": "Changed"})
    assert response.status_code == 400
    assert b"is required." in response.data
    assert admin_records == original