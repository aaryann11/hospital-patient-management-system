import os
import uuid
from datetime import date
from html.parser import HTMLParser

import pytest
from psycopg.conninfo import conninfo_to_dict
from psycopg.pq import TransactionStatus

from app import config_by_name
from app.data import repository
from app.db import get_db


_LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}


def _require_disposable_local_test_database():
    options = conninfo_to_dict(config_by_name["testing"].DATABASE_URL)
    database = options.get("dbname")
    hosts = (options.get("host") or "localhost").split(",")
    host_addresses = (options.get("hostaddr") or "").split(",")
    reset_hosts = [os.environ.get(name) for name in ("PGHOST", "PGHOSTADDR")]
    if (
        database != "hospital_test"
        or options.get("service")
        or any(host not in _LOCAL_HOSTS for host in hosts)
        or any(address and address not in _LOCAL_HOSTS for address in host_addresses)
    ):
        raise RuntimeError("Admin integration tests require localhost/hospital_test.")
    if any(host and host not in _LOCAL_HOSTS for host in reset_hosts) or os.environ.get("PGSERVICE"):
        raise RuntimeError("Admin integration tests require local PostgreSQL reset routing.")


# This module is imported during collection, before conftest's destructive reset fixture runs.
_require_disposable_local_test_database()


@pytest.fixture
def role_client(client, monkeypatch):
    def set_role(role):
        user_id = uuid.uuid4().int % 2_000_000_000 + 1
        user = {"user_id": user_id, "role": role, "display_name": "Integration Test", "is_active": True}
        monkeypatch.setattr(
            repository,
            "get_user_by_id",
            lambda identifier: user if identifier == user_id else None,
        )
        with client.session_transaction() as session:
            session["user_id"] = user_id
        return client

    return set_role


@pytest.fixture
def admin_client(role_client):
    return role_client("admin")


@pytest.fixture
def record_data():
    suffix = uuid.uuid4().hex
    phone_suffix = f"{uuid.uuid4().int % 10_000_000_000:010d}"
    return {
        "department": {
            "department_name": f"Integration Women's Health {suffix}",
            "extension": f"{uuid.uuid4().int % 1_000_000_000:09d}",
        },
        "doctor": {
            "first_name": "O'Integration",
            "last_name": suffix[:12],
            "specialization": "Integration Testing",
            "email": f"doctor-{suffix}@example.invalid",
            "license_number": f"TEST-LIC-{suffix}",
            "dob": date(1984, 5, 6),
        },
        "patient": {
            "first_name": "O'Patient",
            "last_name": suffix[:12],
            "dob": date(1988, 7, 9),
            "gender": "other",
            "contact": f"555{phone_suffix}",
        },
    }


@pytest.fixture
def test_records(app, record_data):
    with app.app_context():
        department_id = repository.create_department(record_data["department"])
        doctor_id = repository.create_doctor({
            **record_data["doctor"],
            "department_id": department_id,
        })
        patient_id = repository.create_patient(record_data["patient"])
    return {
        "department_id": department_id,
        "doctor_id": doctor_id,
        "patient_id": patient_id,
    }


def _doctor_form(data, department_id):
    return {
        **data,
        "department_id": str(department_id),
        "dob": data["dob"].isoformat(),
    }


def _patient_form(data):
    return {**data, "dob": data["dob"].isoformat()}


def _form_value(response, name):
    class InputValueParser(HTMLParser):
        def __init__(self):
            super().__init__()
            self.values = {}

        def handle_starttag(self, tag, attrs):
            attributes = dict(attrs)
            if tag == "input" and attributes.get("name") == name:
                self.values[name] = attributes.get("value", "")

    parser = InputValueParser()
    parser.feed(response.get_data(as_text=True))
    return parser.values.get(name)


def _archive_record(app, sql, record_id):
    with app.app_context():
        connection = get_db()
        with connection.cursor() as cursor:
            cursor.execute(sql, (record_id,))
        connection.commit()


def test_department_create_round_trips_parameterized_values(app, record_data):
    record_data["department"]["department_name"] = f"Women's Integration {uuid.uuid4().hex}"
    with app.app_context():
        department_id = repository.create_department(record_data["department"])
        department = repository.get_department(department_id)

    assert department["department_name"] == record_data["department"]["department_name"]
    assert department["extension"] == record_data["department"]["extension"]


def test_department_edit_persists_changes(app, record_data, test_records):
    updated = {
        "department_name": f"Updated {uuid.uuid4().hex}",
        "extension": record_data["department"]["extension"],
    }
    with app.app_context():
        saved_id = repository.update_department(test_records["department_id"], updated)
        department = repository.get_department(test_records["department_id"])

    assert saved_id == test_records["department_id"]
    assert department["department_name"] == updated["department_name"]


def test_duplicate_department_name_rolls_back_transaction(app, record_data, test_records):
    with app.app_context():
        with pytest.raises(repository.DuplicateValueError) as error:
            repository.create_department(record_data["department"])

        assert error.value.field == "department_name"
        assert get_db().info.transaction_status == TransactionStatus.IDLE
        assert repository.get_department(test_records["department_id"])["department_name"] == record_data["department"]["department_name"]


def test_doctor_create_round_trips_database_fields(app, record_data, test_records):
    doctor_data = {
        **record_data["doctor"],
        "email": f"created-{uuid.uuid4().hex}@example.invalid",
        "license_number": f"CREATED-{uuid.uuid4().hex}",
        "department_id": test_records["department_id"],
    }
    with app.app_context():
        doctor_id = repository.create_doctor(doctor_data)
        doctor = repository.get_doctor(doctor_id)

    assert doctor["first_name"] == record_data["doctor"]["first_name"]
    assert doctor["department_id"] == test_records["department_id"]
    assert doctor["dob"] == record_data["doctor"]["dob"]
    assert doctor["email"] == doctor_data["email"]
    assert doctor["license_number"] == doctor_data["license_number"]


def test_doctor_edit_persists_changes(app, record_data, test_records):
    updated = {
        **record_data["doctor"],
        "first_name": "Updated",
        "email": f"updated-{uuid.uuid4().hex}@example.invalid",
        "license_number": f"UPDATED-{uuid.uuid4().hex}",
        "dob": date(1985, 6, 7),
        "department_id": test_records["department_id"],
    }
    with app.app_context():
        saved_id = repository.update_doctor(test_records["doctor_id"], updated)
        doctor = repository.get_doctor(test_records["doctor_id"])

    assert saved_id == test_records["doctor_id"]
    assert doctor["first_name"] == "Updated"
    assert doctor["email"] == updated["email"]
    assert doctor["license_number"] == updated["license_number"]
    assert doctor["dob"] == updated["dob"]


def test_duplicate_doctor_email_and_license_roll_back(app, record_data, test_records):
    duplicate_cases = (
        (
            "email",
            {
                "email": record_data["doctor"]["email"],
                "license_number": f"OTHER-{uuid.uuid4().hex}",
            },
        ),
        (
            "license_number",
            {
                "email": f"other-{uuid.uuid4().hex}@example.invalid",
                "license_number": record_data["doctor"]["license_number"],
            },
        ),
    )
    with app.app_context():
        for field, unique_values in duplicate_cases:
            duplicate = {
                **record_data["doctor"],
                "department_id": test_records["department_id"],
            }
            duplicate.update(unique_values)
            with pytest.raises(repository.DuplicateValueError) as error:
                repository.create_doctor(duplicate)

            assert error.value.field == field
            assert get_db().info.transaction_status == TransactionStatus.IDLE
            assert repository.get_doctor(test_records["doctor_id"])[field] == record_data["doctor"][field]
            get_db().rollback()

            valid_after_rollback = {
                **record_data["doctor"],
                "email": f"rollback-{uuid.uuid4().hex}@example.invalid",
                "license_number": f"ROLLBACK-{uuid.uuid4().hex}",
                "department_id": test_records["department_id"],
            }
            new_doctor_id = repository.create_doctor(valid_after_rollback)
            assert new_doctor_id is not None
            assert repository.get_doctor(new_doctor_id)["email"] == valid_after_rollback["email"]
            get_db().rollback()


def test_doctor_rejects_unavailable_department(app, record_data, test_records):
    doctor_data = {
        **record_data["doctor"],
        "department_id": 2_147_483_647,
    }
    with app.app_context():
        assert repository.create_doctor(doctor_data) is None


def test_archived_doctor_department_is_retained_only_for_existing_assignment(
    app, admin_client, record_data, test_records
):
    with app.app_context():
        existing_archived_department_id = repository.create_department({
            "department_name": f"Archived Existing {uuid.uuid4().hex}",
            "extension": record_data["department"]["extension"],
        })
        other_archived_department_id = repository.create_department({
            "department_name": f"Archived Other {uuid.uuid4().hex}",
            "extension": record_data["department"]["extension"],
        })
        repository.update_doctor(
            test_records["doctor_id"],
            {**record_data["doctor"], "department_id": existing_archived_department_id},
        )

    _archive_record(
        app,
        "UPDATE departments SET deleted_at = NOW() WHERE dept_id = %s",
        existing_archived_department_id,
    )
    _archive_record(
        app,
        "UPDATE departments SET deleted_at = NOW() WHERE dept_id = %s",
        other_archived_department_id,
    )

    response = admin_client.post(
        f"/admin/doctors/{test_records['doctor_id']}/edit",
        data=_doctor_form(record_data["doctor"], existing_archived_department_id),
    )
    assert response.status_code == 302

    with app.app_context():
        doctor = repository.get_doctor(test_records["doctor_id"])
        assert doctor["department_id"] == existing_archived_department_id
        rejected = repository.update_doctor(
            test_records["doctor_id"],
            {**record_data["doctor"], "department_id": other_archived_department_id},
        )
        assert rejected is None
        assert repository.get_doctor(test_records["doctor_id"])["department_id"] == existing_archived_department_id


def test_patient_create_round_trips_database_fields(app, record_data):
    with app.app_context():
        patient_id = repository.create_patient(record_data["patient"])
        patient = repository.get_patient(patient_id)

    assert patient["first_name"] == record_data["patient"]["first_name"]
    assert patient["dob"] == record_data["patient"]["dob"]
    assert patient["gender"] == record_data["patient"]["gender"]
    assert patient["contact"] == record_data["patient"]["contact"]


def test_patient_edit_persists_changes(app, record_data, test_records):
    updated = {
        **record_data["patient"],
        "first_name": "Updated",
        "dob": date(1989, 8, 10),
        "contact": f"555{uuid.uuid4().int % 10_000_000_000:010d}",
    }
    with app.app_context():
        saved_id = repository.update_patient(test_records["patient_id"], updated)
        patient = repository.get_patient(test_records["patient_id"])

    assert saved_id == test_records["patient_id"]
    assert patient["first_name"] == "Updated"
    assert patient["dob"] == updated["dob"]
    assert patient["contact"] == updated["contact"]


@pytest.mark.parametrize(
    ("field", "invalid_value", "error_text", "preserved"),
    [
        ("gender", "invalid", b"Choose a gender.", b'value="invalid" selected'),
        ("dob", "not-a-date", b"Enter a valid date.", b'value="not-a-date"'),
        ("contact", "+++++++", b"at least 7 digits", b'value="+++++++"'),
    ],
)
def test_invalid_patient_posts_show_field_errors_and_preserve_input(
    admin_client, record_data, field, invalid_value, error_text, preserved
):
    data = _patient_form(record_data["patient"])
    data[field] = invalid_value

    response = admin_client.post("/admin/patients/new", data=data)

    assert response.status_code == 400
    assert error_text in response.data
    assert preserved in response.data


def test_invalid_department_and_doctor_posts_preserve_input(admin_client, record_data):
    department_data = {
        **record_data["department"],
        "extension": "",
    }
    department_response = admin_client.post("/admin/departments/new", data=department_data)
    assert department_response.status_code == 400
    assert b"Extension is required." in department_response.data
    assert _form_value(department_response, "department_name") == record_data["department"]["department_name"]

    doctor_data = _doctor_form(record_data["doctor"], 2_147_483_647)
    doctor_response = admin_client.post("/admin/doctors/new", data=doctor_data)
    assert doctor_response.status_code == 400
    assert b"Choose an available department." in doctor_response.data
    assert b'value="2147483647" selected' in doctor_response.data


def test_duplicate_posts_show_database_field_errors(admin_client, app, record_data, test_records):
    department_response = admin_client.post(
        "/admin/departments/new",
        data=record_data["department"],
    )
    assert department_response.status_code == 400
    assert b"A department with this name already exists." in department_response.data
    assert _form_value(department_response, "department_name") == record_data["department"]["department_name"]

    for field in ("email", "license_number"):
        duplicate_doctor = _doctor_form(record_data["doctor"], test_records["department_id"])
        duplicate_doctor["email"] = f"new-{uuid.uuid4().hex}@example.invalid"
        duplicate_doctor["license_number"] = f"NEW-{uuid.uuid4().hex}"
        duplicate_doctor[field] = record_data["doctor"][field]
        response = admin_client.post("/admin/doctors/new", data=duplicate_doctor)
        assert response.status_code == 400
        assert b"already" in response.data or b"registered" in response.data
        assert duplicate_doctor[field].encode() in response.data


def test_missing_and_archived_records_cannot_be_updated(
    app, admin_client, record_data, test_records
):
    missing_id = 2_147_483_647
    doctor_data = {
        **record_data["doctor"],
        "department_id": test_records["department_id"],
    }
    with app.app_context():
        assert repository.update_department(missing_id, record_data["department"]) is None
        assert repository.update_doctor(missing_id, doctor_data) is None
        assert repository.update_patient(missing_id, record_data["patient"]) is None

    archive_statements = (
        ("UPDATE departments SET deleted_at = NOW() WHERE dept_id = %s", test_records["department_id"]),
        ("UPDATE doctors SET deleted_at = NOW() WHERE doctor_id = %s", test_records["doctor_id"]),
        ("UPDATE patients SET deleted_at = NOW() WHERE patient_id = %s", test_records["patient_id"]),
    )
    for statement, record_id in archive_statements:
        _archive_record(app, statement, record_id)

    with app.app_context():
        assert repository.update_department(test_records["department_id"], record_data["department"]) is None
        assert repository.update_doctor(test_records["doctor_id"], doctor_data) is None
        assert repository.update_patient(test_records["patient_id"], record_data["patient"]) is None

    requests = (
        (f"/admin/departments/{test_records['department_id']}/edit", record_data["department"]),
        (f"/admin/doctors/{test_records['doctor_id']}/edit", _doctor_form(record_data["doctor"], test_records["department_id"])),
        (f"/admin/patients/{test_records['patient_id']}/edit", _patient_form(record_data["patient"])),
    )
    for path, data in requests:
        assert admin_client.post(path, data=data).status_code == 404


def test_successful_create_and_edit_posts_redirect_to_listing(
    app, admin_client, record_data, test_records
):
    created_department = {
        **record_data["department"],
        "department_name": f"Route Created {uuid.uuid4().hex}",
    }
    department_create = admin_client.post("/admin/departments/new", data=created_department)
    assert department_create.status_code == 302
    assert department_create.headers["Location"].endswith("/admin/departments")

    updated_department = {
        **record_data["department"],
        "department_name": f"Edited {uuid.uuid4().hex}",
    }
    department_edit = admin_client.post(
        f"/admin/departments/{test_records['department_id']}/edit",
        data=updated_department,
    )
    assert department_edit.status_code == 302
    assert department_edit.headers["Location"].endswith("/admin/departments")

    doctor_create_data = _doctor_form(record_data["doctor"], test_records["department_id"])
    doctor_create_data["email"] = f"route-{uuid.uuid4().hex}@example.invalid"
    doctor_create_data["license_number"] = f"ROUTE-{uuid.uuid4().hex}"
    doctor_create = admin_client.post("/admin/doctors/new", data=doctor_create_data)
    assert doctor_create.status_code == 302
    assert doctor_create.headers["Location"].endswith("/admin/doctors")

    doctor_edit_data = _doctor_form(record_data["doctor"], test_records["department_id"])
    doctor_edit_data["first_name"] = "RouteEdited"
    doctor_edit_data["email"] = f"edited-{uuid.uuid4().hex}@example.invalid"
    doctor_edit_data["license_number"] = f"EDITED-{uuid.uuid4().hex}"
    doctor_edit = admin_client.post(
        f"/admin/doctors/{test_records['doctor_id']}/edit",
        data=doctor_edit_data,
    )
    assert doctor_edit.status_code == 302
    assert doctor_edit.headers["Location"].endswith("/admin/doctors")

    patient_create_data = _patient_form(record_data["patient"])
    patient_create_data["contact"] = f"555{uuid.uuid4().int % 10_000_000_000:010d}"
    patient_create = admin_client.post("/admin/patients/new", data=patient_create_data)
    assert patient_create.status_code == 302
    assert patient_create.headers["Location"].endswith("/admin/patients")

    patient_edit_data = _patient_form(record_data["patient"])
    patient_edit_data["first_name"] = "RouteEdited"
    patient_edit_data["contact"] = f"555{uuid.uuid4().int % 10_000_000_000:010d}"
    patient_edit = admin_client.post(
        f"/admin/patients/{test_records['patient_id']}/edit",
        data=patient_edit_data,
    )
    assert patient_edit.status_code == 302
    assert patient_edit.headers["Location"].endswith("/admin/patients")

    with app.app_context():
        assert repository.get_department(test_records["department_id"])["department_name"] == updated_department["department_name"]
        assert repository.get_doctor(test_records["doctor_id"])["first_name"] == "RouteEdited"
        assert repository.get_patient(test_records["patient_id"])["first_name"] == "RouteEdited"


def test_admin_access_restrictions_remain_enforced(client, role_client):
    assert client.get("/admin/departments/new").status_code == 302
    patient_client = role_client("patient")
    assert patient_client.get("/admin/departments/new").status_code == 403
    admin_client = role_client("admin")
    assert admin_client.get("/admin/departments/new").status_code == 200
