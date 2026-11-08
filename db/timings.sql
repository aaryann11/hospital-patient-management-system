-- =====================================================================
-- Query timings for the report. Run after seed_large.sql:
--   psql -d hospital_db -f db/timings.sql
-- Each EXPLAIN ANALYZE runs the query for real and prints the plan.
-- Look for "Index Scan" (good: uses an index) vs "Seq Scan" on a big
-- table (reads every row), and the "Execution Time" at the bottom.
-- =====================================================================

\echo '=== 1. Doctor agenda: one doctor, one day ==='
EXPLAIN ANALYZE
SELECT * FROM v_doctor_agenda
WHERE doctor_id = 3 AND appointment_date = DATE '2026-11-10'
ORDER BY start_time;

\echo '=== 2. Patient history: every visit for one patient ==='
EXPLAIN ANALYZE
SELECT * FROM v_patient_history WHERE patient_id = 100;

\echo '=== 3. Patient prescriptions ==='
EXPLAIN ANALYZE
SELECT * FROM prescriptions WHERE patient_id = 100 ORDER BY issue_date DESC;

\echo '=== 4. Login lookup by email ==='
EXPLAIN ANALYZE
SELECT * FROM users WHERE lower(email) = lower('john.smith@gmail.com');

\echo '=== 5. Admin patient search by last name ==='
EXPLAIN ANALYZE
SELECT * FROM patients WHERE last_name = 'Patient1500';