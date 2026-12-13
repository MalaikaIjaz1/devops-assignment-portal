"""JSON file persistence for assignment submissions.

Keeping storage in its own module means the routes never touch the file
system directly; swapping JSON for another store later only affects this file.
"""

import json
import logging
import threading
from pathlib import Path

logger = logging.getLogger(__name__)


class SubmissionStore:
    """Reads and writes the submission list stored in a single JSON file."""

    def __init__(self, file_path):
        self._path = Path(file_path)
        self._lock = threading.Lock()
        self._ensure_file()

    @property
    def path(self):
        """Location of the JSON file that backs the store."""
        return self._path

    def load_all(self):
        """Return every stored submission, oldest first."""
        with self._lock:
            return self._read()

    def append(self, submission):
        """Add one submission without touching existing records."""
        with self._lock:
            submissions = self._read()
            submissions.append(dict(submission))
            self._write(submissions)
        return submission

    def _read(self):
        if not self._path.exists():
            return []

        raw = self._path.read_text(encoding="utf-8")
        if not raw.strip():
            return []

        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            logger.warning("Could not parse %s; treating it as empty.", self._path)
            return []

        if not isinstance(data, list):
            logger.warning("%s does not hold a JSON list; ignoring its content.", self._path)
            return []

        return [item for item in data if isinstance(item, dict)]

    def _write(self, submissions):
        self._path.parent.mkdir(parents=True, exist_ok=True)
        # Write to a temporary file first so a crash cannot truncate the real data.
        temp_path = self._path.with_name(self._path.name + ".tmp")
        temp_path.write_text(
            json.dumps(submissions, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        temp_path.replace(self._path)

    def _ensure_file(self):
        self._path.parent.mkdir(parents=True, exist_ok=True)
        if not self._path.exists():
            self._path.write_text("[]\n", encoding="utf-8")
