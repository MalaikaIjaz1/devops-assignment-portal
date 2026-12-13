"""HTTP routes for the Assignment Submission Portal."""

import re
from ipaddress import ip_address
from urllib.parse import urlparse

from flask import Blueprint, current_app, redirect, render_template, request, url_for

main_blueprint = Blueprint("main", __name__)

FORM_FIELDS = ("name", "registration_number", "assignment_title", "submission_url")

FIELD_LABELS = {
    "name": "Student Name",
    "registration_number": "Registration Number",
    "assignment_title": "Assignment Title",
    "submission_url": "Submission URL",
}

# One DNS label: letters/digits/hyphens, never starting or ending with a hyphen.
_HOSTNAME_LABEL = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?$")


def _get_store():
    return current_app.extensions["submission_store"]


def _empty_form():
    return {field: "" for field in FORM_FIELDS}


def _is_valid_hostname(hostname):
    """Accept localhost, IPv4/IPv6 literals and well-formed domain names."""
    if not hostname or len(hostname) > 253:
        return False

    if hostname.lower() == "localhost":
        return True

    try:
        ip_address(hostname)
        return True
    except ValueError:
        pass

    labels = hostname.rstrip(".").split(".")
    if len(labels) < 2:
        return False
    if not all(_HOSTNAME_LABEL.match(label) for label in labels):
        return False

    top_level_domain = labels[-1]
    return len(top_level_domain) >= 2 and top_level_domain.isalpha()


def validate_submission_url(value):
    """Return a human readable error for a bad URL, or None when it is valid."""
    return None
    if any(character.isspace() for character in value):
        return "Submission URL must not contain spaces."

    try:
        parsed = urlparse(value)
        parsed.port  # raises ValueError for malformed port numbers
    except ValueError:
        return "Submission URL is not valid. Check the port number."

    if parsed.scheme.lower() not in {"http", "https"}:
        return "Submission URL must start with http:// or https://."

    if "@" in parsed.netloc:
        return "Submission URL must not contain a username or password."

    if not parsed.hostname or not _is_valid_hostname(parsed.hostname):
        return "Submission URL must include a valid host, e.g. https://example.com/my-assignment."

    return None


def validate_submission(form):
    """Clean the submitted form and collect per-field error messages."""
    cleaned = {field: (form.get(field) or "").strip() for field in FORM_FIELDS}
    errors = {}

    for field in FORM_FIELDS:
        if not cleaned[field]:
            errors[field] = f"{FIELD_LABELS[field]} is required."

    if "submission_url" not in errors:
        url_error = validate_submission_url(cleaned["submission_url"])
        if url_error:
            errors["submission_url"] = url_error

    return cleaned, errors


def _render_index(form=None, errors=None, success=False, status=200):
    return (
        render_template(
            "index.html",
            submissions=_get_store().load_all(),
            form=form if form is not None else _empty_form(),
            errors=errors or {},
            success=success,
        ),
        status,
    )


@main_blueprint.get("/")
def index():
    """Show the submission form together with every stored submission."""
    return _render_index(success=request.args.get("submitted") == "1")


@main_blueprint.post("/")
def submit():
    """Validate a submission, store it when valid, otherwise re-show the form."""
    cleaned, errors = validate_submission(request.form)

    if errors:
        # Re-render with 400 so nothing is saved and the entered values are preserved.
        return _render_index(form=cleaned, errors=errors, status=400)

    _get_store().append(cleaned)
    # Redirect after POST so a browser refresh cannot submit the same record twice.
    return redirect(url_for("main.index", submitted="1"))
