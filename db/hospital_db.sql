-- =====================================================================
-- Hospital Management Database (PostgreSQL 12+)
-- Built from handwritten notes + suggested extra attributes.
-- Lab Tests intentionally skipped (crossed out in notes).
--
-- HOW TO RUN (pgAdmin / DBeaver / any query tool):
--   1. Create an empty database named hospital_db
--      (pgAdmin: right-click Databases > Create > Database).
--   2. Open the Query Tool ON hospital_db and run this whole script.
-- =====================================================================
DROP VIEW IF EXISTS v_upcoming_appointments, v_doctor_agenda, v_patient_history;
DROP TABLE IF EXISTS payments, invoices, referrals, prescription_items, prescriptions,
  medicines, consultations, appointments, patients, doctor_schedules, doctors,
  rooms, departments, users, roles CASCADE;


CREATE EXTENSION IF NOT EXISTS btree_gist;   -- for no-double-booking constraint

-- ---------------------------------------------------------------------
-- Reusable trigger: keep updated_at current
-- ---------------------------------------------------------------------
CREATE OR REPLACE FUNCTION set_updated_at() RETURNS trigger AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- =====================================================================
-- 1. ROLES
-- =====================================================================
CREATE TABLE roles (
    role_id      INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    role_name    VARCHAR(50)  NOT NULL UNIQUE,   -- Admin, Doctor, Nurse, Receptionist, Pharmacist
    description  TEXT,
    created_at   TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    updated_at   TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

-- =====================================================================
-- 2. USERS (login accounts)
-- =====================================================================
CREATE TABLE users (
    user_id        INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    role_id        INT          NOT NULL REFERENCES roles(role_id),
    username       VARCHAR(50)  NOT NULL UNIQUE,
    email          VARCHAR(150) NOT NULL UNIQUE,
    password_hash  VARCHAR(255) NOT NULL,          -- store a hash, never plain text
    is_active      BOOLEAN      NOT NULL DEFAULT TRUE,
    last_login_at  TIMESTAMPTZ,
    created_at     TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    updated_at     TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    deleted_at     TIMESTAMPTZ
);

-- =====================================================================
-- 3. DEPARTMENTS
-- (head_doctor_id FK is added after doctors exists)
-- =====================================================================
CREATE TABLE departments (
    dept_id         INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    dept_name       VARCHAR(100) NOT NULL UNIQUE,
    description     TEXT,
    extension       VARCHAR(10),
    phone_no        VARCHAR(20),
    location        VARCHAR(150),                  -- building / floor / wing
    email           VARCHAR(150),
    head_doctor_id  INT,                           -- FK added below
    opening_time    TIME,
    closing_time    TIME,
    is_active       BOOLEAN      NOT NULL DEFAULT TRUE,
    created_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    deleted_at      TIMESTAMPTZ,
    CHECK (closing_time IS NULL OR opening_time IS NULL OR closing_time > opening_time)
);

-- =====================================================================
-- 4. ROOMS (suggested)
-- =====================================================================
CREATE TABLE rooms (
    room_id      INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    room_number  VARCHAR(20)  NOT NULL UNIQUE,
    dept_id      INT REFERENCES departments(dept_id),
    floor        SMALLINT,
    created_at   TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    updated_at   TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

-- =====================================================================
-- 5. DOCTORS
-- =====================================================================
CREATE TABLE doctors (
    doctor_id            INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    dept_id              INT          NOT NULL REFERENCES departments(dept_id),
    user_id              INT          UNIQUE REFERENCES users(user_id),  -- replaces "username, password" in notes
    first_name           VARCHAR(50)  NOT NULL,
    middle_name          VARCHAR(50),
    last_name            VARCHAR(50)  NOT NULL,
    gender               VARCHAR(15)  CHECK (gender IN ('male','female','other')),
    dob                  DATE         NOT NULL,
    email                VARCHAR(150) NOT NULL UNIQUE,
    phone                VARCHAR(20),
    specialization       VARCHAR(100) NOT NULL,
    license_number       VARCHAR(50)  NOT NULL UNIQUE,
    qualification        VARCHAR(200),
    years_of_experience  SMALLINT     CHECK (years_of_experience >= 0),
    employment_type      VARCHAR(20)  NOT NULL DEFAULT 'full_time'
                         CHECK (employment_type IN ('full_time','part_time','contract','visiting')),
    hire_date            DATE,
    consultation_fee     NUMERIC(10,2) CHECK (consultation_fee >= 0),
    room_id              INT          REFERENCES rooms(room_id),         -- "room number" in notes
    languages_spoken     VARCHAR(150),
    biography            TEXT,
    profile_photo_url    VARCHAR(255),
    is_active            BOOLEAN      NOT NULL DEFAULT TRUE,
    created_at           TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    updated_at           TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    deleted_at           TIMESTAMPTZ
);

-- Departments <-> Doctors relationship from your notes (doctor_id FK in departments)
ALTER TABLE departments
    ADD CONSTRAINT fk_departments_head_doctor
    FOREIGN KEY (head_doctor_id) REFERENCES doctors(doctor_id) ON DELETE SET NULL;

-- =====================================================================
-- 6. DOCTOR SCHEDULES (suggested)
-- =====================================================================
CREATE TABLE doctor_schedules (
    schedule_id   INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    doctor_id     INT      NOT NULL REFERENCES doctors(doctor_id) ON DELETE CASCADE,
    day_of_week   SMALLINT NOT NULL CHECK (day_of_week BETWEEN 0 AND 6),  -- 0 = Sunday
    start_time    TIME     NOT NULL,
    end_time      TIME     NOT NULL,
    slot_minutes  SMALLINT NOT NULL DEFAULT 15,
    is_available  BOOLEAN  NOT NULL DEFAULT TRUE,
    CHECK (end_time > start_time),
    UNIQUE (doctor_id, day_of_week, start_time)
);

-- =====================================================================
-- 7. PATIENTS
-- =====================================================================
CREATE TABLE patients (
    patient_id                  INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    first_name                  VARCHAR(50)  NOT NULL,
    middle_name                 VARCHAR(50),
    last_name                   VARCHAR(50)  NOT NULL,
    dob                         DATE         NOT NULL,
    gender                      VARCHAR(15)  CHECK (gender IN ('male','female','other')),
    marital_status              VARCHAR(20),
    blood_group                 VARCHAR(3)   CHECK (blood_group IN ('A+','A-','B+','B-','AB+','AB-','O+','O-')),
    contact                     TEXT  NOT NULL,
    user_id                     INT UNIQUE REFERENCES users(user_id),
    email                       VARCHAR(150) UNIQUE,
    address                     VARCHAR(255),
    city                        VARCHAR(100),
    province_state              VARCHAR(100),
    postal_code                 VARCHAR(15),
    country                     VARCHAR(100),
    health_card_number          TEXT  UNIQUE,
    insurance_provider          VARCHAR(100),
    insurance_policy_number     VARCHAR(50),
    emergency_contact_name      VARCHAR(100),
    emergency_contact_phone     VARCHAR(20),
    emergency_contact_relation  VARCHAR(50),
    allergies                   TEXT,
    medical_history             TEXT,
    current_medication          TEXT,
    preferred_language          VARCHAR(50),
    registered_at               TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    is_active                   BOOLEAN      NOT NULL DEFAULT TRUE,
    created_at                  TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    updated_at                  TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    deleted_at                  TIMESTAMPTZ
);

-- =====================================================================
-- 8. APPOINTMENTS
-- =====================================================================
CREATE TABLE appointments (
    appointment_id    INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    patient_id        INT          NOT NULL REFERENCES patients(patient_id),
    doctor_id         INT          NOT NULL REFERENCES doctors(doctor_id),
    appointment_date  DATE         NOT NULL,
    start_time        TIME         NOT NULL,
    end_time          TIME         NOT NULL,
    status            VARCHAR(20)  NOT NULL DEFAULT 'scheduled'
                      CHECK (status IN ('scheduled','confirmed','checked_in','in_progress',
                                        'completed','cancelled','no_show','rescheduled')),
    appointment_type  VARCHAR(30)  NOT NULL DEFAULT 'consultation'
                      CHECK (appointment_type IN ('consultation','follow_up','emergency',
                                                  'routine_checkup','telehealth','procedure')),
    reason_for_visit  TEXT,
    cancel_reason     TEXT,
    booked_by_user_id INT          REFERENCES users(user_id),
    created_at        TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    updated_at        TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    deleted_at        TIMESTAMPTZ,
    CHECK (end_time > start_time),
    -- a doctor cannot be double-booked (cancelled / no-show slots are ignored)
    CONSTRAINT no_doctor_overlap EXCLUDE USING gist (
        doctor_id WITH =,
        tsrange(appointment_date + start_time, appointment_date + end_time) WITH &&
    ) WHERE (status NOT IN ('cancelled','no_show','rescheduled') AND deleted_at IS NULL)
);

-- =====================================================================
-- 9. CONSULTATIONS
-- =====================================================================
CREATE TABLE consultations (
    consultation_id    INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    appointment_id     INT          NOT NULL UNIQUE REFERENCES appointments(appointment_id),
    consultation_date  TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    symptoms           TEXT,
    diagnosis          TEXT,
    treatment_plan     TEXT,
    notes              TEXT,
    -- vitals
    temperature_c      NUMERIC(4,1),
    blood_pressure     VARCHAR(10),                -- e.g. 120/80
    heart_rate_bpm     SMALLINT,
    weight_kg          NUMERIC(5,1),
    height_cm          NUMERIC(5,1),
    follow_up_date     DATE,
    created_at         TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    updated_at         TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

-- =====================================================================
-- 10. MEDICINES (suggested; used by prescription items)
-- =====================================================================
CREATE TABLE medicines (
    medicine_id    INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    medicine_name  VARCHAR(150) NOT NULL,
    generic_name   VARCHAR(150),
    form           VARCHAR(30),                    -- tablet, syrup, injection...
    strength       VARCHAR(50),                    -- e.g. 500 mg
    manufacturer   VARCHAR(100),
    unit_price     NUMERIC(10,2) CHECK (unit_price >= 0),
    is_active      BOOLEAN      NOT NULL DEFAULT TRUE,
    created_at     TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    UNIQUE (medicine_name, strength, form)
);

-- =====================================================================
-- 11. PRESCRIPTIONS
-- =====================================================================
CREATE TABLE prescriptions (
    prescription_id         INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    consultation_id         INT          NOT NULL REFERENCES consultations(consultation_id),
    patient_id              INT          NOT NULL REFERENCES patients(patient_id),
    issue_date              DATE         NOT NULL DEFAULT CURRENT_DATE,
    valid_until             DATE,
    status                  VARCHAR(20)  NOT NULL DEFAULT 'active'
                            CHECK (status IN ('active','dispensed','expired','cancelled')),
    notes                   TEXT,
    created_at              TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    updated_at              TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

-- =====================================================================
-- 12. PRESCRIPTION ITEMS
-- =====================================================================
CREATE TABLE prescription_items (
    item_id          INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    prescription_id  INT          NOT NULL REFERENCES prescriptions(prescription_id) ON DELETE CASCADE,
    medicine_id      INT          NOT NULL REFERENCES medicines(medicine_id),
    dosage           VARCHAR(50)  NOT NULL,        -- e.g. 1 tablet
    frequency        VARCHAR(50)  NOT NULL,        -- e.g. twice daily
    duration_days    SMALLINT     CHECK (duration_days > 0),
    quantity         SMALLINT     CHECK (quantity > 0),
    instructions     TEXT,                         -- e.g. after meals
    created_at       TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

-- =====================================================================
-- 13. REFERRALS
-- =====================================================================
CREATE TABLE referrals (
    referral_id            INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    patient_id             INT          NOT NULL REFERENCES patients(patient_id),
    referring_doctor_id    INT          NOT NULL REFERENCES doctors(doctor_id),
    referred_dept_id       INT          NOT NULL REFERENCES departments(dept_id),
    referred_doctor_id     INT          REFERENCES doctors(doctor_id),   -- optional specific doctor
    consultation_id        INT          REFERENCES consultations(consultation_id),
    referral_date          DATE         NOT NULL DEFAULT CURRENT_DATE,
    reason                 TEXT         NOT NULL,
    urgency                VARCHAR(15)  NOT NULL DEFAULT 'routine'
                           CHECK (urgency IN ('routine','urgent','emergency')),
    status                 VARCHAR(20)  NOT NULL DEFAULT 'pending'
                           CHECK (status IN ('pending','accepted','completed','declined','cancelled')),
    notes                  TEXT,
    created_at             TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    updated_at             TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    CHECK (referred_doctor_id IS NULL OR referred_doctor_id <> referring_doctor_id)
);

-- =====================================================================
-- 14. INVOICES (suggested)
-- =====================================================================
CREATE TABLE invoices (
    invoice_id       INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    patient_id       INT           NOT NULL REFERENCES patients(patient_id),
    appointment_id   INT           REFERENCES appointments(appointment_id),
    invoice_date     DATE          NOT NULL DEFAULT CURRENT_DATE,
    due_date         DATE,
    subtotal         NUMERIC(10,2) NOT NULL DEFAULT 0 CHECK (subtotal >= 0),
    tax_amount       NUMERIC(10,2) NOT NULL DEFAULT 0 CHECK (tax_amount >= 0),
    discount_amount  NUMERIC(10,2) NOT NULL DEFAULT 0 CHECK (discount_amount >= 0),
    total_amount     NUMERIC(10,2) GENERATED ALWAYS AS (subtotal + tax_amount - discount_amount) STORED,
    status           VARCHAR(20)   NOT NULL DEFAULT 'unpaid'
                     CHECK (status IN ('unpaid','partial','paid','cancelled','refunded')),
    created_at       TIMESTAMPTZ   NOT NULL DEFAULT NOW(),
    updated_at       TIMESTAMPTZ   NOT NULL DEFAULT NOW()
);

-- =====================================================================
-- 15. PAYMENTS (suggested)
-- =====================================================================
CREATE TABLE payments (
    payment_id      INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    invoice_id      INT           NOT NULL REFERENCES invoices(invoice_id),
    amount          NUMERIC(10,2) NOT NULL CHECK (amount > 0),
    payment_method  VARCHAR(20)   NOT NULL
                    CHECK (payment_method IN ('cash','debit','credit','insurance','online')),
    reference_no    VARCHAR(60),
    paid_at         TIMESTAMPTZ   NOT NULL DEFAULT NOW(),
    received_by     INT           REFERENCES users(user_id)
);

-- =====================================================================
-- INDEXES on common lookups
-- =====================================================================
CREATE INDEX idx_users_role            ON users(role_id);
CREATE INDEX idx_doctors_dept          ON doctors(dept_id);
CREATE INDEX idx_doctors_name          ON doctors(last_name, first_name);
CREATE INDEX idx_patients_name         ON patients(last_name, first_name);
CREATE INDEX idx_appt_patient          ON appointments(patient_id);
CREATE INDEX idx_appt_doctor_date      ON appointments(doctor_id, appointment_date);
CREATE INDEX idx_rx_patient            ON prescriptions(patient_id);
CREATE INDEX idx_rx_items_rx           ON prescription_items(prescription_id);
CREATE INDEX idx_rx_consultation       ON prescriptions(consultation_id);
CREATE INDEX idx_referrals_patient     ON referrals(patient_id);
CREATE INDEX idx_invoices_patient      ON invoices(patient_id);

-- =====================================================================
-- updated_at triggers
-- =====================================================================
DO $$
DECLARE t TEXT;
BEGIN
    FOREACH t IN ARRAY ARRAY['roles','users','departments','rooms','doctors','patients',
                             'appointments','consultations','prescriptions','referrals','invoices']
    LOOP
        EXECUTE format('CREATE TRIGGER trg_%I_updated_at BEFORE UPDATE ON %I
                        FOR EACH ROW EXECUTE FUNCTION set_updated_at();', t, t);
    END LOOP;
END $$;

-- =====================================================================
-- Handy view: upcoming appointments
-- =====================================================================
CREATE VIEW v_upcoming_appointments AS
SELECT a.appointment_id, a.appointment_date, a.start_time, a.end_time, a.status,
       p.first_name || ' ' || p.last_name AS patient,
       d.first_name || ' ' || d.last_name AS doctor,
       dep.dept_name, r.room_number
FROM appointments a
JOIN patients p     ON p.patient_id = a.patient_id
JOIN doctors d      ON d.doctor_id  = a.doctor_id
JOIN departments dep ON dep.dept_id = d.dept_id
LEFT JOIN rooms r   ON r.room_id    = d.room_id
WHERE a.appointment_date >= CURRENT_DATE
  AND a.status IN ('scheduled','confirmed')
  AND a.deleted_at IS NULL
ORDER BY a.appointment_date, a.start_time;

-- =====================================================================
-- Doctor agenda: one row per appointment, with the patient's name and
-- whether a consultation has been recorded yet.
-- Use: SELECT * FROM v_doctor_agenda WHERE doctor_id = %s AND appointment_date = %s
-- =====================================================================
CREATE VIEW v_doctor_agenda AS
SELECT a.appointment_id, a.doctor_id, a.patient_id,
       a.appointment_date, a.start_time, a.end_time,
       a.status, a.appointment_type, a.reason_for_visit,
       p.first_name || ' ' || p.last_name AS patient_name,
       r.room_number,
       (c.consultation_id IS NOT NULL)    AS has_consultation
FROM appointments a
JOIN patients p          ON p.patient_id     = a.patient_id
JOIN doctors d           ON d.doctor_id      = a.doctor_id
LEFT JOIN rooms r        ON r.room_id        = d.room_id
LEFT JOIN consultations c ON c.appointment_id = a.appointment_id
WHERE a.deleted_at IS NULL;

-- =====================================================================
-- Patient history: one row per appointment, newest first, with the
-- consultation and prescription (if any). Empty columns = not seen yet.
-- Use: SELECT * FROM v_patient_history WHERE patient_id = %s
-- =====================================================================
CREATE VIEW v_patient_history AS
SELECT a.appointment_id, a.patient_id, a.doctor_id,
       a.appointment_date, a.start_time, a.status,
       'Dr. ' || d.first_name || ' ' || d.last_name AS doctor_name,
       dep.dept_name,
       c.consultation_id, c.symptoms, c.diagnosis, c.treatment_plan, c.notes,
       rx.prescription_id, rx.issue_date
FROM appointments a
JOIN doctors d            ON d.doctor_id       = a.doctor_id
JOIN departments dep      ON dep.dept_id       = d.dept_id
LEFT JOIN consultations c ON c.appointment_id  = a.appointment_id
LEFT JOIN prescriptions rx ON rx.consultation_id = c.consultation_id
WHERE a.deleted_at IS NULL
ORDER BY a.appointment_date DESC, a.start_time DESC;