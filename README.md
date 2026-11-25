# Hospital & Patient Management System

---

<<<<<<< Updated upstream
## Current status

The Flask application includes public pages and Admin, Doctor and Patient workflows backed by PostgreSQL. The contact form is a demo: it does not send or save messages.
=======
A web app for a small clinic, built with Flask and PostgreSQL. Admins manage
departments, doctors, patients, user accounts and appointments; doctors see their
agenda and record consultations with prescriptions; patients book appointments and
see their prescriptions and visit history.

## Features
- **Role-based access** for Admin, Doctor and Patient. Every page checks the role, and
  doctors and patients can only open their own records (anything else returns 404).
- **Admin:** create and edit departments, doctors and patients; create, link, enable and
  disable user accounts; archive, restore and permanently delete records; book and
  cancel appointments for any patient.
- **Doctor:** agenda, appointment list, consultation form that saves the consultation,
  prescription and its medicines in one transaction, and each patient's history.
- **Patient:** book and cancel appointments, view prescriptions and a visit timeline.
- **Security:** bcrypt password hashing, CSRF protection on every form, parameterized
  SQL, and Fernet encryption of patient phone numbers and diagnoses in the database.
- **Database rules:** PostgreSQL rejects double-booking a doctor, and archived
  records are soft-deleted (`deleted_at`) so they can be restored.
>>>>>>> Stashed changes

---


## Requirements
 - python3
 - git
 - PostgreSQL 15
 
## How to set it up
Run this in your VSCode terminal:
```bash
git clone https://github.com/aaryann11/hospital-patient-management-system.git
cd hospital-patient-management-system

python3 -m venv .venv              
# 1. create a private Python environment for this project
source .venv/bin/activate           
#activate it (do this in every new terminal)
pip install -r requirements.txt     
# 2. install Flask and the other packages

cp .env.example .env                
# 3. create YOUR OWN settings file (never committed)
python3 -c "import secrets; print(secrets.token_hex(32))"
```

## Open `.env` and set:

```bash
APP_CONFIG=development
SECRET_KEY=<the long random string from step 3>
FERNET_KEY=<output of the command below>
DATABASE_URL=postgresql://localhost/hospital_db
TEST_DATABASE_URL=postgresql://localhost/hospital_test
```

<<<<<<< Updated upstream
Set `DATABASE_URL` to your own PostgreSQL database and `FERNET_KEY` to a valid Fernet key. Keep both private. Store the key securely: replacing it makes previously encrypted data unreadable.
=======
Generate `FERNET_KEY` (the key that encrypts sensitive columns) with:
```bash
python3 -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```
After editing `.env`, open a new VS Code terminal so it picks up the new values.
Then build the database (see **Database setup** below): `sh db/reset.sh`.
>>>>>>> Stashed changes

## Run Server:
```bash
python run.py                       
# 4. start the server
```

<<<<<<< Updated upstream
Open **http://127.0.0.1:5002**.
=======
Open **http://127.0.0.1:5002** and log in with one of the demo accounts below.
>>>>>>> Stashed changes

---

## Project structure

```
HMS/
<<<<<<< Updated upstream
├── run.py                 # Starts the server. Run: python run.py
├── config.py              # All settings, one class per environment
├── requirements.txt       # Python packages to install
├── .env.example           # Template for .env (placeholders only, committed)
├── .env                   # YOUR secrets (NOT committed, see .gitignore)
├── .gitignore             # Files Git must never track
├── .vscode/launch.json    # F5 debugger setup for VS Code
└── app/
    ├── __init__.py        # create_app(): builds the Flask app
    └── routes/            # One file (blueprint) per area of the app
        ├── __init__.py    # Empty; marks routes/ as a Python package
        ├── public.py      # Pages anyone can see: /, /about, /departments, /doctors, /contact
        ├── auth.py        # Login / logout
        ├── admin.py       # /admin/...
        ├── doctor.py      # /doctor/...
        ├── records.py     # Admin archive, restore and purge
        └── patient.py     # /patient/...
=======
├── run.py                  # Starts the server: python run.py
├── config.py               # Settings per environment (development, testing, production)
├── requirements.txt
├── .env.example            # Template for .env (placeholders only)
├── app/
│   ├── __init__.py         # create_app(): settings, blueprints, error pages, key check
│   ├── db.py               # One PostgreSQL connection per request
│   ├── security.py         # Login session and role_required()
│   ├── crypto.py           # Fernet encrypt/decrypt for sensitive columns
│   ├── admin_forms.py      # Validation for department, doctor and patient forms
│   ├── accounts.py         # Validation for user accounts
│   ├── booking.py          # Booking form rules and time slots
│   ├── consultations.py    # Consultation and prescription form rules
│   ├── data/repository.py  # Every SQL query lives here
│   ├── routes/             # public, auth, admin, doctor, patient, records (archive)
│   ├── templates/          # Jinja pages, one folder per role
│   └── static/             # Clinic template CSS, JS and images
├── db/
│   ├── hospital_db.sql     # Schema: tables, constraints, indexes, views
│   ├── seed.sql            # Demo data
│   ├── encrypt_seed.py     # Encrypts the demo data's sensitive columns
│   ├── reset.sh            # Rebuilds a database from the files above
│   ├── seed_large.sql      # ~12,000 appointments for timings
│   └── timings.sql         # EXPLAIN ANALYZE for the report
└── tests/                  # 260 pytest tests against hospital_test
>>>>>>> Stashed changes
```

---

## What each part does, and why

### `.env` and `config.py`: settings and secrets

- **`.env`** holds secrets such as `SECRET_KEY` (which signs login cookies). Each person has their own, and it is **never committed**: `.gitignore` blocks it. Anyone with the secret key could forge a login, so it must not be on GitHub.
- **`.env.example`** is committed so everyone knows which settings exist. It contains placeholders only.
- **`config.py`** reads `.env` (via `load_dotenv()`) and groups settings into classes:

```python
class Config:                     
    # shared by every environment
    SITE_NAME = "Clinic HMS"
    SECRET_KEY = os.environ.get("SECRET_KEY")
    SESSION_COOKIE_HTTPONLY = True        
    # JavaScript can't read the login cookie
    SESSION_COOKIE_SAMESITE = "Lax"       
    # cookie isn't sent with other sites' form posts
<<<<<<< Updated upstream
  ```
=======
    DATABASE_URL = os.environ.get("DATABASE_URL")
    FERNET_KEY = os.environ.get("FERNET_KEY")
```
>>>>>>> Stashed changes

### create_app(): the app factory

Instead of one global `app = Flask(...)`, we build the app inside a function, `create_app()`. Why:

- **Tests** can call `create_app("testing")` to get a fresh app with test settings.
- **No circular imports.** Blueprint files never need to import a global `app`.
- **One place** where everything gets wired together (settings, blueprints, and later CSRF, login and error pages).

### Blueprints: one file per area of the app

A **blueprint** is a group of related routes in its own file. We have one per role plus `public` and `auth`.

**What a blueprint file looks like:**

```python
from flask import Blueprint

bp = Blueprint("admin", __name__)   # "admin" = the blueprint's name, used in url_for()

@bp.route("/")                      # with the /admin prefix, this answers /admin/
def dashboard():                    # function name = the endpoint "admin.dashboard"
    return "Admin dashboard"        # what the browser receives (a template later)
```

**How it gets plugged in** (`register_blueprints()` in `app/__init__.py`):

```python
from .routes.admin import bp as admin_bp            # "as admin_bp" renames it,
app.register_blueprint(admin_bp, url_prefix="/admin")   # since every file calls its blueprint "bp"
```

### Main URLs

<<<<<<< Updated upstream
| URL | Blueprint | Function (endpoint) |
|---|---|---|
| `/` | public | `public.index` |
| `/about` | public | `public.about` |
| `/departments` | public | `public.departments` |
| `/doctors` | public | `public.doctors` |
| `/contact` | public | `public.contact` |
| `/admin/` | admin | `admin.dashboard` |
| `/doctor/` | doctor | `doctor.dashboard` |
| `/patient/` | patient | `patient.dashboard` |
=======
| Area | URLs |
|---|---|
| Public | `/`, `/about`, `/departments`, `/doctors`, `/contact`, `/login` |
| Admin | `/admin/` dashboard, `/departments`, `/doctors`, `/patients` (each with `/new` and `/<id>/edit`), `/users`, `/appointments`, `/archive` |
| Archive actions | `/admin/records/<kind>/<id>/archive`, `/restore`, `/purge` |
| Doctor | `/doctor/` agenda, `/appointments`, `/appointments/<id>/consultation`, `/patients/<id>/history` |
| Patient | `/patient/` dashboard, `/appointments` (and `/new`), `/prescriptions`, `/history` |
>>>>>>> Stashed changes

Full list: `flask --app run routes`.

---

## Team rules

- **Never commit `.env`** or put secrets in code. Check with `git status` before committing.
- **One branch per feature**, merged through a pull request that someone else reviews:
  ```bash
  git switch main && git pull
  git switch -c feature/<short-name>
  # ...work, commit often...
  git add . && git commit -m "Describe what changed"
  git push -u origin feature/<short-name>     # then open a Pull Request on GitHub
  ```
- **SQL:** always pass values as parameters, e.g. `cur.execute("... WHERE id = %s", (id,))`. Never build SQL with f-strings, because that allows SQL injection.

---

## Database setup (PostgreSQL)

One-time setup on a Mac:

~~~bash
brew install postgresql@15
brew services start postgresql@15
~~~

Add this line to your `.env` (it's also in `.env.example`):

~~~
DATABASE_URL=postgresql://localhost/hospital_db
~~~
Also set `FERNET_KEY` (see above). `reset.sh` uses it to encrypt the demo data.

`db/reset.sh` drops and recreates its target database. With no argument it targets `hospital_db`; never run it against a database containing data you need. Confirm the database name, host and port and obtain approval before any reset.

All demo accounts use the password `demo1234`: `admin@hms.local`, `john.smith@gmail.com`,
`karen.doe@gmail.com`, `mark.hamil@example.com`, `anne.hathaway@example.com`.

The pytest session fixture automatically drops and rebuilds `hospital_test`. It always passes that database name to the reset script, independently of `TEST_DATABASE_URL`. Verify that the reset and application connections target the same disposable server and database before running pytest. Do not run pytest against a `hospital_test` database whose contents must be preserved.

| File | What it is |
|---|---|
| `db/hospital_db.sql` | Tables, constraints, indexes, views. Change the schema here, through a pull request. |
| `db/seed.sql` | Small demo data matching the tests. |
<<<<<<< Updated upstream
| `db/reset.sh` | Drops and rebuilds its named database, then encrypts demo data. Defaults to `hospital_db`. |
| `db/seed_large.sql` | Optional: about 12,000 appointments for query timings. Run after `reset.sh`. |
=======
| `db/reset.sh` | Drops and rebuilds `hospital_db` from the two files above. |
| `db/seed_large.sql` | Optional: about 12,000 appointments for query timings. Run after `reset.sh`. Then run python3 db/encrypt_seed.py hospital_db|
>>>>>>> Stashed changes
| `db/timings.sql` | `EXPLAIN ANALYZE` on the main queries, for the report. |
| db/encrypt_seed.py | Encrypts sensitive columns of the demo data. reset.sh runs it. |

### Troubleshooting

- **`Password:` prompt or `password authentication failed`:** another PostgreSQL install
  (from postgresql.org) is running. Use its `postgres` password in `DATABASE_URL`
  (`postgresql://postgres:PASSWORD@localhost/hospital_db`), or stop it and use Homebrew's.
- **`connection refused` / `No such file or directory`:** the server isn't running.
  Run `brew services start postgresql@15`.
- **`program "postgres" is needed by pg_ctl`:** a broken install. Run `brew reinstall postgresql@15`.
- **`missing "=" after "change-me"`:** your terminal still has an old `DATABASE_URL`.
  Open a new terminal (or run `unset DATABASE_URL`).
- **Windows:** install PostgreSQL from postgresql.org, use the `postgres` password in
  `DATABASE_URL`, and run `db/reset.sh` from Git Bash.
- **`FERNET_KEY missing or invalid`:** generate a key (see the `.env` section), save `env`, then open a new terminal; an old terminal keeps the previous value.


## Running the tests

```bash
python -m pytest -q
```
pytest rebuilds the `hospital_test` database before the run. Expect 260 passed.

## Credits

Front-end based on the [Clinic template by BootstrapMade](https://bootstrapmade.com/),
used under its free licence (credit kept in the site footer).

Built for <COSC4606> by Pratham Gandhi, Aaryan Desai, Aarshi, Senuri and Shubh.