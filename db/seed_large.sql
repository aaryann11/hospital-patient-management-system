-- =====================================================================
-- LARGE demo data for query timings (report: Results section).
-- Adds 10 doctors, 2,000 patients and roughly 12,000 appointments with
-- consultations and prescriptions. Fake data only (emails end in @seed.test).
--
-- Run AFTER db/reset.sh:   psql -d hospital_db -f db/seed_large.sql
-- Undo: run db/reset.sh again (rebuilds with the small demo data only).
-- The demo logins and the 4 demo appointments are not touched.
-- =====================================================================

SELECT setseed(0.42);   -- same "random" data every time, so timings are comparable

-- 10 extra doctors, alternating Cardiology (1) and Neurology (2). No login accounts.
INSERT INTO doctors (dept_id, first_name, last_name, dob, email, specialization, license_number)
SELECT 1 + (n % 2),
       'Seed', 'Doctor' || n,
       DATE '1970-01-01' + (n * 400),
       'doctor' || n || '@seed.test',
       CASE WHEN n % 2 = 0 THEN 'Cardiology' ELSE 'Neurology' END,
       'LIC-SEED-' || n
FROM generate_series(1, 10) AS n;

-- 2,000 patients. No login accounts.
INSERT INTO patients (first_name, last_name, dob, gender, blood_group, contact, email)
SELECT 'Seed', 'Patient' || n,
       DATE '1940-01-01' + (random() * 25000)::int,
       (ARRAY['male','female','other'])[1 + (n % 3)],
       (ARRAY['A+','A-','B+','B-','AB+','AB-','O+','O-'])[1 + (n % 8)],
       '705-555-' || lpad((n % 10000)::text, 4, '0'),
       'patient' || n || '@seed.test'
FROM generate_series(1, 2000) AS n;

-- Appointments: every seed doctor, every weekday from June 1 to Dec 31 2026,
-- 8 half-hour slots from 09:00. Each slot is used once per doctor, so the
-- no-double-booking constraint is never violated.
WITH seed_doctors  AS (SELECT doctor_id FROM doctors WHERE email LIKE '%@seed.test'),
     seed_patients AS (SELECT array_agg(patient_id) AS ids FROM patients WHERE email LIKE '%@seed.test'),
     days  AS (SELECT d::date AS day FROM generate_series(DATE '2026-06-01', DATE '2026-12-31', INTERVAL '1 day') AS d
               WHERE extract(isodow FROM d) < 6),
     slots AS (SELECT TIME '09:00' + s * INTERVAL '30 minutes' AS start_time FROM generate_series(0, 7) AS s)
INSERT INTO appointments (patient_id, doctor_id, appointment_date, start_time, end_time, status, reason_for_visit)
SELECT sp.ids[1 + floor(random() * array_length(sp.ids, 1))::int],
       sd.doctor_id, days.day, slots.start_time, slots.start_time + INTERVAL '30 minutes',
       CASE WHEN days.day >= CURRENT_DATE THEN 'scheduled'
            WHEN random() < 0.08          THEN 'no_show'
            ELSE 'completed' END,
       'Seed visit'
FROM seed_doctors sd, seed_patients sp, days, slots;

-- A consultation for every completed seed appointment.
INSERT INTO consultations (appointment_id, consultation_date, symptoms, diagnosis, notes)
SELECT a.appointment_id, a.appointment_date + a.start_time,
       'Seed symptoms', (ARRAY['Common Flu','Migraine','Hypertension','Arrhythmia','Seizure follow-up'])[1 + (a.appointment_id % 5)],
       'Seed notes'
FROM appointments a
JOIN doctors d ON d.doctor_id = a.doctor_id
WHERE d.email LIKE '%@seed.test' AND a.status = 'completed';

-- A prescription (with one item) for about half of those consultations.
INSERT INTO prescriptions (consultation_id, patient_id, issue_date)
SELECT c.consultation_id, a.patient_id, a.appointment_date
FROM consultations c
JOIN appointments a ON a.appointment_id = c.appointment_id
WHERE c.notes = 'Seed notes' AND c.consultation_id % 2 = 0;

INSERT INTO prescription_items (prescription_id, medicine_id, dosage, frequency, duration_days)
SELECT rx.prescription_id, 1 + (rx.prescription_id % 2), '1 tablet', 'Twice daily', 7
FROM prescriptions rx
JOIN consultations c ON c.consultation_id = rx.consultation_id
WHERE c.notes = 'Seed notes';

ANALYZE;   -- refresh PostgreSQL's statistics so it plans queries for the new data size

-- Row counts, so you can see what was added.
SELECT 'doctors' AS table_name, count(*) FROM doctors
UNION ALL SELECT 'patients',      count(*) FROM patients
UNION ALL SELECT 'appointments',  count(*) FROM appointments
UNION ALL SELECT 'consultations', count(*) FROM consultations
UNION ALL SELECT 'prescriptions', count(*) FROM prescriptions;