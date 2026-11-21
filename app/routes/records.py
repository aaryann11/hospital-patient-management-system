"""Archive, restore and purge (Shubh). Admin only.

URLs look like /admin/records/doctor/3/archive. "kind" is department, doctor
or patient.
"""
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from ..data import repository
from ..security import role_required

bp = Blueprint("records", __name__)

# Where to go back to after archiving each kind of record.
LIST_PAGES = {
    "department": "admin.departments",
    "doctor": "admin.doctors",
    "patient": "admin.patients",
}


@bp.before_request
@role_required("admin")
def _require_admin():
    """Runs before EVERY route in this file."""


def _record_or_404(kind, record_id):
    if kind not in repository.ARCHIVE_TABLES:
        abort(404)
    record = getattr(repository, f"get_{kind}")(record_id)  # get_department, get_doctor or get_patient
    if record is None:
        abort(404)
    return record


def record_name(kind, record):
    """The name shown in messages and typed to confirm a purge."""
    if kind == "department":
        return record["department_name"]
    name = f"{record['first_name']} {record['last_name']}"
    return f"Dr. {name}" if kind == "doctor" else name


@bp.route("/<kind>/<int:record_id>/archive", methods=["POST"])
def archive(kind, record_id):
    record = _record_or_404(kind, record_id)
    name = record_name(kind, record)
    try:
        if repository.archive_record(kind, record_id):
            flash(f"{name} archived. You can restore it from the Archive page.", "success")
        else:
            flash(f"{name} is already archived.", "info")
    except repository.RecordInUseError as error:
        flash(f"{name} can't be archived yet: {error}", "warning")
    return redirect(url_for(LIST_PAGES[kind]))


@bp.route("/<kind>/<int:record_id>/restore", methods=["POST"])
def restore(kind, record_id):
    record = _record_or_404(kind, record_id)
    if repository.restore_record(kind, record_id):
        flash(f"{record_name(kind, record)} restored.", "success")
    return redirect(url_for("admin.archive"))


@bp.route("/<kind>/<int:record_id>/purge", methods=["GET", "POST"])
def purge(kind, record_id):
    record = _record_or_404(kind, record_id)
    if not record["is_archived"]:
        abort(404)  # only archived records can be purged
    name = record_name(kind, record)
    error = None
    if request.method == "POST":
        if request.form.get("confirm_name", "").strip() != name:
            error = f'Type "{name}" exactly to confirm.'
        else:
            try:
                repository.purge_record(kind, record_id)
            except repository.RecordInUseError as in_use:
                flash(str(in_use), "warning")
            else:
                flash(f"{name} was permanently deleted.", "success")
            return redirect(url_for("admin.archive"))

    return render_template(
        "admin/purge_confirm.html",
        kind=kind,
        record_id=record_id,
        name=name,
        error=error,
    ), (400 if error else 200)

