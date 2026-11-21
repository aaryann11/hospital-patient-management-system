import re
import unittest
from datetime import date
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import psycopg

from app import create_app
from app.admin_forms import validate_department, validate_doctor, validate_patient
from app.data import repository


DEPARTMENT = {"department_name": "Test unit", "extension": "101"}
DOCTOR = {
    "first_name": "Avery", "last_name": "Test", "department_id": "11",
    "specialization": "Care", "email": "doctor@example.invalid",
    "license_number": "LIC-21", "dob": "1980-01-02",
}
PATIENT = {
    "first_name": "Morgan", "last_name": "Test", "dob": "1980-03-05",
    "gender": "other", "contact": "5550001234",
}


class ValidationTests(unittest.TestCase):
    def test_department_required_and_length(self):
        self.assertEqual(set(validate_department({})[1]), {"department_name", "extension"})
        self.assertIn("department_name", validate_department({**DEPARTMENT, "department_name": "x" * 101})[1])
        self.assertIn("extension", validate_department({**DEPARTMENT, "extension": "x" * 11})[1])
        self.assertEqual(validate_department({"department_name": " Unit ", "extension": " 101 "})[0],
                         {"department_name": "Unit", "extension": "101"})

    def test_doctor_fields_are_validated_and_normalized(self):
        data, errors = validate_doctor({**DOCTOR, "email": "DOCTOR@EXAMPLE.INVALID"}, {11})
        self.assertFalse(errors)
        self.assertEqual(data["email"], "doctor@example.invalid")
        self.assertEqual(data["dob"], date(1980, 1, 2))
        self.assertEqual(data["department_id"], 11)
        invalid = {**DOCTOR, "email": "invalid", "dob": "2999-01-01", "department_id": "999"}
        self.assertEqual(set(validate_doctor(invalid, {11})[1]), {"email", "dob", "department_id"})
        self.assertIn("license_number", validate_doctor({**DOCTOR, "license_number": ""}, {11})[1])

    def test_patient_gender_dob_and_application_phone_rules(self):
        self.assertFalse(validate_patient(PATIENT)[1])
        invalid = {**PATIENT, "gender": "invalid", "contact": "+++++++", "dob": "not-a-date"}
        self.assertEqual(set(validate_patient(invalid)[1]), {"gender", "contact", "dob"})
        self.assertIn("contact", validate_patient({**PATIENT, "contact": "1" * 21})[1])
        self.assertIn("dob", validate_patient({**PATIENT, "dob": "1899-12-31"})[1])


class RepositoryWriteTests(unittest.TestCase):
    def test_all_writes_are_parameterized_and_commit(self):
        doctor_data = {**DOCTOR, "department_id": 11, "dob": date(1980, 1, 2)}
        patient_data = {**PATIENT, "dob": date(1980, 3, 5)}
        cases = (
            (repository.create_department, (DEPARTMENT,)),
            (repository.update_department, (11, DEPARTMENT)),
            (repository.create_doctor, (doctor_data,)),
            (repository.update_doctor, (21, doctor_data)),
            (repository.create_patient, (patient_data,)),
            (repository.update_patient, (31, patient_data)),
        )
        app = create_app("testing")
        for operation, arguments in cases:
            with self.subTest(operation=operation.__name__):
                connection = MagicMock()
                cursor = connection.cursor.return_value.__enter__.return_value
                cursor.fetchone.return_value = {"id": 71}
                with patch.object(repository, "get_db", return_value=connection), app.app_context():
                    self.assertEqual(operation(*arguments), 71)
                sql, params = cursor.execute.call_args.args
                self.assertIn("%s", sql)
                self.assertIsInstance(params, tuple)
                if operation.__name__.startswith("update_"):
                    self.assertIn("deleted_at IS NULL", sql)
                connection.commit.assert_called_once()
                connection.rollback.assert_not_called()

    def test_missing_update_returns_none(self):
        connection = MagicMock()
        connection.cursor.return_value.__enter__.return_value.fetchone.return_value = None
        with patch.object(repository, "get_db", return_value=connection):
            self.assertIsNone(repository.update_department(999, DEPARTMENT))

    def test_database_error_rolls_back(self):
        connection = MagicMock()
        connection.cursor.return_value.__enter__.return_value.execute.side_effect = psycopg.Error("synthetic failure")
        with patch.object(repository, "get_db", return_value=connection):
            with self.assertRaises(psycopg.Error):
                repository.create_department(DEPARTMENT)
        connection.rollback.assert_called_once()
        connection.commit.assert_not_called()

    def test_known_unique_violations_map_to_the_correct_field(self):
        class FakeUniqueViolation(psycopg.errors.UniqueViolation):
            def __init__(self, constraint):
                super().__init__("synthetic duplicate")
                self.constraint = constraint

            @property
            def diag(self):
                return SimpleNamespace(constraint_name=self.constraint)

        for constraint, field in (
            ("departments_dept_name_key", "department_name"),
            ("doctors_email_key", "email"),
            ("doctors_license_number_key", "license_number"),
        ):
            with self.subTest(constraint=constraint):
                connection = MagicMock()
                connection.cursor.return_value.__enter__.return_value.execute.side_effect = FakeUniqueViolation(constraint)
                with patch.object(repository, "get_db", return_value=connection):
                    with self.assertRaises(repository.DuplicateValueError) as caught:
                        repository.create_department(DEPARTMENT)
                self.assertEqual(caught.exception.field, field)
                connection.rollback.assert_called_once()


class AdminFormRouteTests(unittest.TestCase):
    def setUp(self):
        self.connect_guard = patch("app.db.psycopg.connect", side_effect=AssertionError("Database connection forbidden"))
        self.connect_guard.start()
        self.addCleanup(self.connect_guard.stop)
        self.app = create_app("testing")
        self.app.config["WTF_CSRF_ENABLED"] = False
        self.client = self.app.test_client()
        with self.client.session_transaction() as session:
            session["user_id"] = 801
        self.user_lookup = patch.object(repository, "get_user_by_id", return_value={
            "user_id": 801, "role": "admin", "is_active": True,
        })
        self.user_lookup.start()
        self.addCleanup(self.user_lookup.stop)

    def test_form_endpoints_are_unique_and_support_get_and_post(self):
        endpoints = (
            "admin.department_new", "admin.department_edit", "admin.doctor_new",
            "admin.doctor_edit", "admin.patient_new", "admin.patient_edit",
        )
        rules = list(self.app.url_map.iter_rules())
        for endpoint in endpoints:
            with self.subTest(endpoint=endpoint):
                matching = [rule for rule in rules if rule.endpoint == endpoint]
                self.assertEqual(len(matching), 1)
                self.assertTrue({"GET", "POST"}.issubset(matching[0].methods))
        self.assertNotIn("nurse", self.app.blueprints)

    def test_create_and_edit_forms_render_with_existing_values(self):
        department = {"department_id": 11, "department_name": "Test unit", "extension": "101", "is_archived": False}
        doctor = {**DOCTOR, "doctor_id": 21, "department_id": 11, "dob": date(1980, 1, 2), "is_archived": False}
        patient = {**PATIENT, "patient_id": 31, "dob": date(1980, 3, 5), "is_archived": False}
        with patch.object(repository, "list_departments", return_value=[department]), \
                patch.object(repository, "get_department", return_value=department), \
                patch.object(repository, "get_doctor", return_value=doctor), \
                patch.object(repository, "get_patient", return_value=patient):
            for path in ("/admin/departments/new", "/admin/doctors/new", "/admin/patients/new"):
                with self.subTest(path=path):
                    response = self.client.get(path)
                    self.assertEqual(response.status_code, 200)
                    self.assertIn(b'name="csrf_token"', response.data)
            for path, values in (
                ("/admin/departments/11/edit", (b"Test unit", b'101')),
                ("/admin/doctors/21/edit", (b"LIC-21", b"1980-01-02")),
                ("/admin/patients/31/edit", (b"Morgan", b"1980-03-05")),
            ):
                with self.subTest(path=path):
                    response = self.client.get(path)
                    self.assertEqual(response.status_code, 200)
                    for value in values:
                        self.assertIn(value, response.data)

    def test_successful_creates_and_updates_redirect(self):
        cases = (
            ("/admin/departments/new", "create_department", DEPARTMENT, None, None),
            ("/admin/departments/11/edit", "update_department", DEPARTMENT, "get_department", {"department_id": 11, "is_archived": False}),
            ("/admin/doctors/new", "create_doctor", DOCTOR, None, None),
            ("/admin/doctors/21/edit", "update_doctor", DOCTOR, "get_doctor", {"doctor_id": 21, "department_id": 11, "is_archived": False}),
            ("/admin/patients/new", "create_patient", PATIENT, None, None),
            ("/admin/patients/31/edit", "update_patient", PATIENT, "get_patient", {"patient_id": 31, "is_archived": False}),
        )
        departments = [{"department_id": 11, "department_name": "Unit", "is_archived": False}]
        for path, operation, data, lookup, record in cases:
            with self.subTest(path=path), patch.object(repository, operation, return_value=71) as save, \
                    patch.object(repository, "list_departments", return_value=departments):
                if lookup:
                    with patch.object(repository, lookup, return_value=record):
                        response = self.client.post(path, data=data)
                else:
                    response = self.client.post(path, data=data)
                self.assertEqual(response.status_code, 302)
                save.assert_called_once()

    def test_invalid_input_and_duplicate_errors_preserve_values(self):
        with patch.object(repository, "create_department") as save:
            response = self.client.post("/admin/departments/new", data={"department_name": "Keep this", "extension": ""})
            self.assertEqual(response.status_code, 400)
            self.assertIn(b'value="Keep this"', response.data)
            self.assertIn(b"Extension is required.", response.data)
            save.assert_not_called()
        with patch.object(repository, "create_department", side_effect=repository.DuplicateValueError("department_name", "Duplicate department")):
            response = self.client.post("/admin/departments/new", data=DEPARTMENT)
            self.assertEqual(response.status_code, 400)
            self.assertIn(b"Duplicate department", response.data)
            self.assertIn(b'value="Test unit"', response.data)

        departments = [{"department_id": 11, "department_name": "Unit", "is_archived": False}]
        for field in ("email", "license_number"):
            with self.subTest(field=field), patch.object(repository, "list_departments", return_value=departments), \
                    patch.object(repository, "create_doctor", side_effect=repository.DuplicateValueError(field, "Duplicate doctor field")):
                response = self.client.post("/admin/doctors/new", data=DOCTOR)
                self.assertEqual(response.status_code, 400)
                self.assertIn(b"Duplicate doctor field", response.data)
                self.assertIn(b'value="doctor@example.invalid"', response.data)

    def test_invalid_select_values_are_preserved(self):
        with patch.object(repository, "list_departments", return_value=[]), \
                patch.object(repository, "create_doctor") as save:
            response = self.client.post("/admin/doctors/new", data={**DOCTOR, "department_id": "999"})
            self.assertEqual(response.status_code, 400)
            self.assertIn(b'value="999" selected', response.data)
            save.assert_not_called()
        with patch.object(repository, "create_patient") as save:
            response = self.client.post("/admin/patients/new", data={**PATIENT, "gender": "invalid"})
            self.assertEqual(response.status_code, 400)
            self.assertIn(b'value="invalid" selected', response.data)
            save.assert_not_called()

    def test_archived_existing_doctor_department_can_be_kept_but_missing_cannot(self):
        doctor = {"doctor_id": 21, "department_id": 11, "is_archived": False}
        archived_department = {"department_id": 11, "department_name": "Old", "is_archived": True}
        with patch.object(repository, "get_doctor", return_value=doctor), \
                patch.object(repository, "list_departments", return_value=[]), \
                patch.object(repository, "get_department", return_value=archived_department), \
                patch.object(repository, "update_doctor", return_value=21) as save:
            self.assertEqual(self.client.post("/admin/doctors/21/edit", data=DOCTOR).status_code, 302)
            save.assert_called_once()
        with patch.object(repository, "get_doctor", return_value=doctor), \
                patch.object(repository, "list_departments", return_value=[]), \
                patch.object(repository, "get_department", return_value=None), \
                patch.object(repository, "update_doctor") as save:
            self.assertEqual(self.client.post("/admin/doctors/21/edit", data=DOCTOR).status_code, 400)
            save.assert_not_called()

    def test_missing_update_never_reports_success(self):
        cases = (
            ("/admin/departments/11/edit", DEPARTMENT, "get_department", {"department_id": 11, "is_archived": False}, "update_department"),
            ("/admin/doctors/21/edit", DOCTOR, "get_doctor", {"doctor_id": 21, "department_id": 11, "is_archived": False}, "update_doctor"),
            ("/admin/patients/31/edit", PATIENT, "get_patient", {"patient_id": 31, "is_archived": False}, "update_patient"),
        )
        departments = [{"department_id": 11, "department_name": "Unit", "is_archived": False}]
        for path, data, lookup, record, operation in cases:
            with self.subTest(path=path), patch.object(repository, lookup, return_value=record), \
                    patch.object(repository, operation, return_value=None), \
                    patch.object(repository, "list_departments", return_value=departments):
                response = self.client.post(path, data=data)
                self.assertEqual(response.status_code, 400 if operation == "update_doctor" else 404)
                if operation == "update_doctor":
                    self.assertIn(b"Choose an available department.", response.data)

        doctor = {"doctor_id": 21, "department_id": 11, "is_archived": False}
        with patch.object(repository, "get_doctor", side_effect=[doctor, None]), \
                patch.object(repository, "update_doctor", return_value=None), \
                patch.object(repository, "list_departments", return_value=departments):
            self.assertEqual(self.client.post("/admin/doctors/21/edit", data=DOCTOR).status_code, 404)

    def test_missing_create_result_never_reports_success(self):
        cases = (
            ("/admin/departments/new", DEPARTMENT, "create_department"),
            ("/admin/doctors/new", DOCTOR, "create_doctor"),
            ("/admin/patients/new", PATIENT, "create_patient"),
        )
        departments = [{"department_id": 11, "department_name": "Unit", "is_archived": False}]
        for path, data, operation in cases:
            with self.subTest(path=path), patch.object(repository, operation, return_value=None), \
                    patch.object(repository, "list_departments", return_value=departments):
                response = self.client.post(path, data=data)
                self.assertEqual(response.status_code, 400 if operation == "create_doctor" else 409)
                if operation == "create_doctor":
                    self.assertIn(b"Choose an available department.", response.data)

    def test_missing_or_archived_record_does_not_save(self):
        for record in (None, {"department_id": 11, "is_archived": True}):
            with self.subTest(record=record), patch.object(repository, "get_department", return_value=record), \
                    patch.object(repository, "update_department") as save:
                self.assertEqual(self.client.post("/admin/departments/11/edit", data=DEPARTMENT).status_code, 404)
                save.assert_not_called()

    def test_role_guard_blocks_non_admin(self):
        with patch.object(repository, "get_user_by_id", return_value={"user_id": 801, "role": "patient", "is_active": True}), \
                patch.object(repository, "create_department") as save:
            self.assertEqual(self.client.post("/admin/departments/new", data=DEPARTMENT).status_code, 403)
            save.assert_not_called()

    def test_csrf_requires_token_and_accepts_valid_token(self):
        self.app.config["WTF_CSRF_ENABLED"] = True
        with patch.object(repository, "create_department", return_value=71) as save:
            self.assertEqual(self.client.post("/admin/departments/new", data=DEPARTMENT).status_code, 400)
            save.assert_not_called()
            page = self.client.get("/admin/departments/new")
            token = re.search(rb'name="csrf_token" value="([^"]+)"', page.data)
            self.assertIsNotNone(token)
            response = self.client.post("/admin/departments/new", data={**DEPARTMENT, "csrf_token": token.group(1).decode()})
            self.assertEqual(response.status_code, 302)
            save.assert_called_once()


if __name__ == "__main__":
    unittest.main()