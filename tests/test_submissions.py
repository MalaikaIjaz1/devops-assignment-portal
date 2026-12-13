"""Automated tests for the Assignment Submission Portal.

Only the three test cases required by the assignment are kept here. Each test
gets its own temporary JSON file, so data/submissions.json is never touched.
"""

import json

import pytest

from app import create_app

VALID_PAYLOAD = {
    "name": "Ali Khan",
    "registration_number": "FA24-BCS-001",
    "assignment_title": "DevOps Lab Mid",
    "submission_url": "https://github.com/example/assignment",
}


@pytest.fixture
def data_file(tmp_path):
    """Isolated JSON storage file for a single test."""
    return tmp_path / "submissions.json"


@pytest.fixture
def client(data_file):
    """Flask test client wired to the temporary JSON file."""
    app = create_app({"TESTING": True, "DATA_FILE": str(data_file)})
    return app.test_client()


def read_stored_submissions(data_file):
    """Return the parsed JSON content written by the application."""
    return json.loads(data_file.read_text(encoding="utf-8"))


def test_successful_submission_is_saved_and_listed(client, data_file):
    """Complete details and a valid URL must be saved and displayed."""
    response = client.post("/", data=VALID_PAYLOAD)

    assert response.status_code == 302
    assert response.headers["Location"] == "/?submitted=1"

    body = client.get("/?submitted=1").get_data(as_text=True)
    assert "Ali Khan" in body
    assert "FA24-BCS-001" in body
    assert "DevOps Lab Mid" in body
    assert "https://github.com/example/assignment" in body
    assert "No submissions yet" not in body

    stored = read_stored_submissions(data_file)
    assert stored == [VALID_PAYLOAD]


def test_submission_without_registration_number_is_rejected(client, data_file):
    """A missing registration number must be rejected and not saved."""
    response = client.post("/", data=dict(VALID_PAYLOAD, registration_number=""))

    assert response.status_code == 400
    body = response.get_data(as_text=True)
    assert "Registration Number is required." in body
    assert "was not saved" in body
    assert read_stored_submissions(data_file) == []
    assert "<td>Ali Khan</td>" not in client.get("/").get_data(as_text=True)


def test_submission_with_invalid_url_is_rejected(client, data_file):
    """An invalid URL must be rejected and not saved."""
    response = client.post("/", data=dict(VALID_PAYLOAD, submission_url="invalid-url"))

    assert response.status_code == 400
    body = response.get_data(as_text=True)
    assert "Submission URL must start with http:// or https://." in body
    assert "was not saved" in body
    assert read_stored_submissions(data_file) == []
    assert "<td>Ali Khan</td>" not in client.get("/").get_data(as_text=True)
