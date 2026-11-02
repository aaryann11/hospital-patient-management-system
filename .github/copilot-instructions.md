# Copilot Instructions

## Application Structure
- This is a Flask app created by `create_app()` in `app/__init__.py`; `run.py` invokes the factory and serves on `127.0.0.1:5002`.
- Route areas are Flask blueprints in `app/routes/`: `public` and `auth` have no prefix; `admin`, `doctor`, and `patient` use matching URL prefixes. Register new blueprints in `register_blueprints()`.
- Requests pass through `load_current_user()` before dispatch. Shared settings and environment selection live in `config.py` (`APP_CONFIG`: `development`, `testing`, or `production`).
- The only template currently present is `app/templates/base.html`; existing routes mostly return placeholder text, so do not assume the README's described pages or routes exist.

## Data and Behavior
- Route handlers should use `app/data/repository.py` for data access rather than reaching directly into `sample_data.py`. The repository currently reads in-memory lists and returns copies of records.
- `repository.list_appointments()` enriches appointment rows with patient, doctor, and department names. Patient history composes appointments, consultations, and prescriptions, newest first.
- The repository contains TODOs for future SQL-backed queries. PostgreSQL (`psycopg`) and `DATABASE_URL` are not currently wired into the data layer; preserve the repository boundary when changing storage.
- `app/security.py` is explicitly a development stand-in: it selects a user using `DEV_USER_ID` (default `1`) and `role_required()` does not enforce roles. Do not describe or rely on it as real authentication/authorization.
- Sample clinical data and accounts are defined in `app/data/sample_data.py`. Keep changes consistent across the linked IDs in users, patients, doctors, appointments, consultations, and prescriptions.

## Local Conventions
- Each route module exports `bp = Blueprint("<area>", __name__)`; define routes on `bp` and use `url_for("<blueprint>.<view>")` for internal links rather than hard-coded paths.
- Keep data lookup and record composition in `repository.py`; keep URL handling in the relevant blueprint. Existing repository lookup functions return `None` for missing IDs, so routes must decide how to respond.
- Settings are loaded with `python-dotenv`. `create_app()` raises if `SECRET_KEY` is unset; `TestingConfig` supplies a test-only key.
- Never commit `.env` or put secrets in source. `.env.example` contains placeholders, not usable production credentials.

## Team Collaboration Rules
- Follow the team's development plan and assigned file ownership. Person C owns role-specific routes and templates; coordinate before editing files assigned to another teammate.
- Preserve existing Blueprint names, function signatures, template blocks, repository methods, and URL conventions.
- Inspect the relevant implementation before generating code. Do not invent database columns, repository methods, or routes that are not established by the code or team plan.
- Use a dedicated feature branch and submit changes through a pull request.
- The development authentication stand-in is not secure and must not be treated as real authentication or authorization.

## Developer Workflow
- Create and activate a virtual environment, then install dependencies: `py -m venv .venv`, `.venv\Scripts\Activate.ps1`, and `pip install -r requirements.txt` (use `python3 -m venv .venv` and `source .venv/bin/activate` on macOS/Linux).
- Copy `.env.example` to `.env` and replace `SECRET_KEY` with a random value before starting the app: `python -c "import secrets; print(secrets.token_hex(32))"`.
- Start locally with `python run.py`; inspect registered endpoints with `flask --app run routes`.
- `pytest` is a project dependency, but no test files are currently checked in. Run `pytest` after adding or changing tests; do not claim tests passed without running it.

## Known Documentation Gap
- `README.md` and `.gitignore` currently contain merge-conflict markers, and parts of the README describe routes and features that are not present in the code. Verify behavior against the Python modules before following or updating those sections.