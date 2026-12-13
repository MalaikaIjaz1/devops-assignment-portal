"""Local HTTP receiver for automated test reports.

The receiver only receives, validates and stores reports produced by the
Jenkins pipeline. It never executes tests itself.

It listens on 0.0.0.0:5001 so the Jenkins Agent can reach it through
http://host.docker.internal:5001/report.

Usage:  python receiver/server.py
"""

import json
from pathlib import Path

from flask import Flask, jsonify, request

PROJECT_ROOT = Path(__file__).resolve().parent.parent
REPORT_FILE = PROJECT_ROOT / "test-report.json"

REQUIRED_TEXT_FIELDS = ("repository", "branch", "commit_sha", "run_id", "timestamp")
COUNT_FIELDS = ("total", "passed", "failed")
ALLOWED_TEST_RESULTS = ("passed", "failed", "skipped")
ALLOWED_REPORT_STATUSES = ("passed", "failed")

app = Flask(__name__)


def _is_non_empty_string(value):
    return isinstance(value, str) and bool(value.strip())


def _is_count(value):
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def validate_report(payload):
    """Return the list of validation problems; an empty list means the report is valid."""
    if not isinstance(payload, dict):
        return ["Request body must be a JSON object."]

    errors = []

    for field in REQUIRED_TEXT_FIELDS:
        if not _is_non_empty_string(payload.get(field)):
            errors.append(f"'{field}' must be a non-empty string.")

    tests = payload.get("tests")
    if not isinstance(tests, list):
        errors.append("'tests' must be a list of test results.")
        tests = []

    for index, test in enumerate(tests):
        if not isinstance(test, dict):
            errors.append(f"'tests[{index}]' must be an object.")
            continue
        if not _is_non_empty_string(test.get("name")):
            errors.append(f"'tests[{index}].name' must be a non-empty string.")
        if test.get("result") not in ALLOWED_TEST_RESULTS:
            errors.append(f"'tests[{index}].result' must be one of: {', '.join(ALLOWED_TEST_RESULTS)}.")
        failure_message = test.get("failure_message")
        if failure_message is not None and not isinstance(failure_message, str):
            errors.append(f"'tests[{index}].failure_message' must be a string or null.")

    for field in COUNT_FIELDS:
        if not _is_count(payload.get(field)):
            errors.append(f"'{field}' must be a non-negative integer.")

    if payload.get("status") not in ALLOWED_REPORT_STATUSES:
        errors.append(f"'status' must be one of: {', '.join(ALLOWED_REPORT_STATUSES)}.")

    if errors:
        return errors

    # Cross-check the summary so a report cannot claim a result its own test list contradicts.
    passed = sum(1 for test in tests if test["result"] == "passed")
    failed = sum(1 for test in tests if test["result"] == "failed")

    if payload["total"] != len(tests):
        errors.append("'total' must equal the number of entries in 'tests'.")
    if payload["passed"] != passed:
        errors.append(f"'passed' must equal the number of passed tests ({passed}).")
    if payload["failed"] != failed:
        errors.append(f"'failed' must equal the number of failed tests ({failed}).")
    if payload["status"] == "passed" and failed:
        errors.append("'status' cannot be 'passed' when a test has failed.")

    return errors


@app.post("/report")
def receive_report():
    """Validate the incoming report and overwrite test-report.json with it."""
    payload = request.get_json(force=True, silent=True)
    if payload is None:
        return jsonify({"error": "Request body must contain valid JSON."}), 400

    errors = validate_report(payload)
    if errors:
        return jsonify({"error": "Invalid test report.", "details": errors}), 400

    REPORT_FILE.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    print(
        f"[receiver] saved report ({payload['status']}, "
        f"{payload['passed']}/{payload['total']} passed) -> {REPORT_FILE}"
    )
    return (
        jsonify(
            {
                "status": "saved",
                "file": REPORT_FILE.name,
                "report_status": payload["status"],
                "total": payload["total"],
            }
        ),
        201,
    )


if __name__ == "__main__":
    print(f"[receiver] listening on http://0.0.0.0:5001/report (saving to {REPORT_FILE})")
    app.run(host="0.0.0.0", port=5001)
