-- =====================================================================
-- Demo data for development and tests. NOT for real patients.
-- Matches app/data/sample_data.py so the same logins and IDs work.
-- Every demo account's password is: demo1234
-- Run after hospital_db.sql (db/reset.sh does both).
-- =====================================================================

INSERT INTO roles (role_name, description) VALUES
 ('admin',        'Full system access'),
 ('doctor',       'Clinical access'),
 ('receptionist', 'Booking and billing'),
 ('patient',      'Own records only');

INSERT INTO departments (dept_name, extension, phone_no, location, opening_time, closing_time) VALUES
 ('Cardiology', '101', '705-555-0101', 'Block A, Floor 2', '08:00', '17:00'),   -- dept_id 1
 ('Neurology',  '102', '705-555-0102', 'Block B, Floor 1', '08:00', '17:00');   -- dept_id 2

INSERT INTO rooms (room_number, dept_id, floor) VALUES
 ('A-201', 1, 2),   -- room_id 1
 ('B-105', 2, 1);   -- room_id 2

-- Same bcrypt hash of "demo1234" for every demo user.
-- role_id is looked up by name so the order of the roles above doesn't matter.
INSERT INTO users (role_id, username, email, password_hash) VALUES
 ((SELECT role_id FROM roles WHERE role_name = 'admin'),   'admin',         'admin@hms.local',
  '$2b$12$TvyuO1dMvLhptAnkRTOtueOA5ws4Je4XcVjUh//A9rv0prNuQFxcq'),                  -- user_id 1
 ((SELECT role_id FROM roles WHERE role_name = 'doctor'),  'john.smith',    'john.smith@gmail.com',
  '$2b$12$TvyuO1dMvLhptAnkRTOtueOA5ws4Je4XcVjUh//A9rv0prNuQFxcq'),                  -- user_id 2
 ((SELECT role_id FROM roles WHERE role_name = 'doctor'),  'karen.doe',     'karen.doe@gmail.com',
  '$2b$12$TvyuO1dMvLhptAnkRTOtueOA5ws4Je4XcVjUh//A9rv0prNuQFxcq'),                  -- user_id 3
 ((SELECT role_id FROM roles WHERE role_name = 'patient'), 'mark.hamil',    'mark.hamil@example.com',
  '$2b$12$TvyuO1dMvLhptAnkRTOtueOA5ws4Je4XcVjUh//A9rv0prNuQFxcq'),                  -- user_id 4
 ((SELECT role_id FROM roles WHERE role_name = 'patient'), 'anne.hathaway', 'anne.hathaway@example.com',
  '$2b$12$TvyuO1dMvLhptAnkRTOtueOA5ws4Je4XcVjUh//A9rv0prNuQFxcq');                  -- user_id 5

INSERT INTO doctors (dept_id, user_id, first_name, last_name, gender, dob, email,
                     specialization, license_number, room_id) VALUES
 (1, 2, 'John',  'Smith', 'male',   '1975-03-14', 'john.smith@gmail.com',
  'Pediatric Cardiology', 'LIC-10001', 1),                                          -- doctor_id 1
 (2, 3, 'Karen', 'Doe',   'female', '1983-07-02', 'karen.doe@gmail.com',
  'Epilepsy',             'LIC-10002', 2);                                          -- doctor_id 2

UPDATE departments SET head_doctor_id = 1 WHERE dept_id = 1;
UPDATE departments SET head_doctor_id = 2 WHERE dept_id = 2;

INSERT INTO patients (user_id, first_name, last_name, dob, gender, blood_group, contact, email,
                      city, province_state, country) VALUES
 (4, 'Mark', 'Hamil',    '1951-09-25', 'male',   'A+', '8963126784', 'mark.hamil@example.com',
  'Sault Ste. Marie', 'Ontario', 'Canada'),                                         -- patient_id 1
 (5, 'Anne', 'Hathaway', '1982-11-12', 'female', 'B-', '9156784366', 'anne.hathaway@example.com',
  'Sault Ste. Marie', 'Ontario', 'Canada');                                         -- patient_id 2

INSERT INTO appointments (patient_id, doctor_id, appointment_date, start_time, end_time,
                          status, reason_for_visit) VALUES
 (1, 1, '2026-10-27', '10:30', '11:00', 'completed', 'Fever and cough'),           -- appointment_id 1
 (1, 2, '2026-10-20', '14:00', '14:30', 'completed', 'Headaches'),                 -- appointment_id 2
 (2, 1, '2026-11-03', '09:00', '09:30', 'scheduled', 'Chest pain'),                -- appointment_id 3
 (1, 1, '2026-11-10', '11:30', '12:00', 'scheduled', 'Follow-up');                 -- appointment_id 4

INSERT INTO consultations (appointment_id, symptoms, diagnosis, notes) VALUES
 (1, 'Mild fever, whooping cough, pain in the back.', 'Common Flu',
  'Prescribed antibiotics, antihistamines, Tylenol and a flu shot since the patient is not up to date with their vaccines.');

INSERT INTO medicines (medicine_name, generic_name, form, strength) VALUES
 ('Tylenol', 'Acetaminophen', 'tablet', '100 mg'),
 ('Aspirin', 'Acetylsalicylic acid', 'tablet', '81 mg');

INSERT INTO prescriptions (consultation_id, patient_id, issue_date) VALUES
 (1, 1, '2026-10-27');

INSERT INTO prescription_items (prescription_id, medicine_id, dosage, frequency, duration_days, instructions) VALUES
 (1, 1, '100 mg', 'Daily', 7, 'Mornings, after food and Evenings, after food');