# Hospital & Patient Management System

---

## Current status

The Flask application includes public pages and Admin, Doctor and Patient workflows backed by PostgreSQL. The contact form is a demo: it does not send or save messages.

---


## Requirements
 - python3
 - git
 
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
SECRET_KEY=<paste the long random string you just generated using Step #3>
```

Set `DATABASE_URL` to your own PostgreSQL database and `FERNET_KEY` to a valid Fernet key. Keep both private. Store the key securely: replacing it makes previously encrypted data unreadable.

## Run Server:
```bash
python run.py                       
# 4. start the server
```

Open **http://127.0.0.1:5002**.

---

## Project structure

```
HMS/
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
  ```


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

### Current URLs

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

To see the live list at any time: `flask --app run routes`.

---

## How to add things

### Add a page to an existing area

Open the right blueprint file and add a route:

```python
@bp.route("/appointments")          # in doctor.py → /doctor/appointments
def appointments():
    return "Doctor appointments"
```

Function names must be unique within a file. Save the file; the server reloads by itself (or press Cmd+Shift+F5 in the debugger).

### Link to a page

Never hard-code URLs like `href="/doctor/appointments"`. Use `url_for` with `"<blueprint>.<function>"`:

```python
url_for("doctor.appointments")      # → "/doctor/appointments"
```

If a URL changes later, every link built with `url_for` keeps working.

### Add a new blueprint

1. Create `app/routes/<name>.py` with `bp = Blueprint("<name>", __name__)` and its routes.
2. In `register_blueprints()`, import it (`from .routes.<name> import bp as <name>_bp`) and register it (`app.register_blueprint(<name>_bp, url_prefix="/<name>")`).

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

`db/reset.sh` drops and recreates its target database. With no argument it targets `hospital_db`; never run it against a database containing data you need. Confirm the database name, host and port and obtain approval before any reset.

All demo accounts use the password `demo1234`: `admin@hms.local`, `john.smith@gmail.com`,
`karen.doe@gmail.com`, `mark.hamil@example.com`, `anne.hathaway@example.com`.

The pytest session fixture automatically drops and rebuilds `hospital_test`. It always passes that database name to the reset script, independently of `TEST_DATABASE_URL`. Verify that the reset and application connections target the same disposable server and database before running pytest. Do not run pytest against a `hospital_test` database whose contents must be preserved.

| File | What it is |
|---|---|
| `db/hospital_db.sql` | Tables, constraints, indexes, views. Change the schema here, through a pull request. |
| `db/seed.sql` | Small demo data matching the tests. |
| `db/reset.sh` | Drops and rebuilds its named database, then encrypts demo data. Defaults to `hospital_db`. |
| `db/seed_large.sql` | Optional: about 12,000 appointments for query timings. Run after `reset.sh`. |
| `db/timings.sql` | `EXPLAIN ANALYZE` on the main queries, for the report. |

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
