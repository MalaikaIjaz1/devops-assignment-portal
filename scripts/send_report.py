"""Send the generated test-report.json to the local report receiver.

The receiver runs on the host outside Docker, so the default URL uses
host.docker.internal to reach it from inside the Jenkins Agent container.

Usage:  python scripts/send_report.py
"""

import os
import sys
from pathlib import Path

import requests

PROJECT_ROOT = Path(__file__).resolve().parent.parent
REPORT_FILE = PROJECT_ROOT / "test-report.json"
DEFAULT_REPORT_URL = "http://host.docker.internal:5001/report"


def main():
    report_url = os.environ.get("TEST_REPORT_URL", DEFAULT_REPORT_URL)

    if not REPORT_FILE.exists():
        print(f"[send] {REPORT_FILE} does not exist; nothing to send.", file=sys.stderr)
        return 1

    payload = REPORT_FILE.read_bytes()
    try:
        response = requests.post(
            report_url,
            data=payload,
            headers={"Content-Type": "application/json"},
            timeout=15,
        )
        response.raise_for_status()
    except requests.RequestException as error:
        print(f"[send] delivery to {report_url} failed: {error}", file=sys.stderr)
        return 1

    print(f"[send] Test report delivered to {report_url} -> HTTP {response.status_code} {response.text.strip()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
