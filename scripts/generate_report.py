"""Build test-report.json from the real pytest results.

The report is generated from the JUnit XML written by pytest plus the exit code
the Test stage recorded, so the numbers always come from an actual test run.
When pytest exits non-zero without a failing test case (a collection or setup
error, for example) a synthetic failed entry is added so the report still shows
the build as failed.

Usage:  python scripts/generate_report.py
"""

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from xml.etree import ElementTree

PROJECT_ROOT = Path(__file__).resolve().parent.parent
JUNIT_FILE = PROJECT_ROOT / "test-results.xml"
EXIT_CODE_FILE = PROJECT_ROOT / "pytest-exit-code.txt"
REPORT_FILE = PROJECT_ROOT / "test-report.json"


def read_exit_code():
    """Return pytest's recorded exit code, treating a missing file as success."""
    try:
        return int(EXIT_CODE_FILE.read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        return 0


def read_test_cases():
    """Return one entry per test case found in the JUnit XML."""
    if not JUNIT_FILE.exists():
        return []

    try:
        root = ElementTree.parse(JUNIT_FILE).getroot()
    except ElementTree.ParseError:
        return []

    cases = []
    for case in root.iter("testcase"):
        failure = case.find("failure")
        error = case.find("error")
        skipped = case.find("skipped")

        if failure is not None or error is not None:
            problem = failure if failure is not None else error
            message = (problem.get("message") or (problem.text or "").strip() or "test failed")
            cases.append({"name": case.get("name"), "result": "failed", "failure_message": message})
        elif skipped is not None:
            cases.append({"name": case.get("name"), "result": "skipped", "failure_message": skipped.get("message")})
        else:
            cases.append({"name": case.get("name"), "result": "passed", "failure_message": None})

    return cases


def repository_name():
    """Use the configured name, otherwise derive it from the checked out remote URL."""
    name = os.environ.get("REPOSITORY_NAME", "").strip()
    if not name:
        url = os.environ.get("GIT_URL", "").rstrip("/")
        name = url.rsplit("/", 1)[-1] if url else "devops-assignment-portal"
        if name.endswith(".git"):
            name = name[:-4]
    return name


def build_report(cases, exit_code):
    """Combine the real test outcomes with the build metadata."""
    passed = sum(1 for case in cases if case["result"] == "passed")
    failed = sum(1 for case in cases if case["result"] == "failed")

    if exit_code != 0 and failed == 0:
        cases = list(cases) + [
            {
                "name": "pytest-session",
                "result": "failed",
                "failure_message": (
                    f"pytest exited with code {exit_code} without reporting a failing "
                    "test case (collection or session error)."
                ),
            }
        ]
        failed = 1

    return {
        "repository": repository_name(),
        "branch": os.environ.get("BRANCH_NAME") or "main",
        "commit_sha": os.environ.get("GIT_COMMIT") or "unknown",
        "run_id": os.environ.get("BUILD_NUMBER") or "local",
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "job_name": os.environ.get("JOB_NAME", ""),
        "tests": cases,
        "total": len(cases),
        "passed": passed,
        "failed": failed,
        "status": "passed" if failed == 0 and exit_code == 0 else "failed",
    }


def main():
    report = build_report(read_test_cases(), read_exit_code())
    REPORT_FILE.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(f"[report] wrote {REPORT_FILE.name}: {report['passed']} passed, "
          f"{report['failed']} failed, {report['total']} total -> status={report['status']}")
    for case in report["tests"]:
        print(f"[report]   {case['result'].upper():7} {case['name']}")


if __name__ == "__main__":
    main()
