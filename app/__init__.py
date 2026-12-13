"""Application factory for the Assignment Submission Portal."""

from pathlib import Path

from flask import Flask

from app.routes import main_blueprint
from app.storage import SubmissionStore

# Project root, so templates and data are found regardless of the working directory.
BASE_DIR = Path(__file__).resolve().parent.parent
TEMPLATE_FOLDER = BASE_DIR / "templates"
DEFAULT_DATA_FILE = BASE_DIR / "data" / "submissions.json"


def create_app(test_config=None):
    """Create and configure the Flask application."""
    app = Flask(__name__, template_folder=str(TEMPLATE_FOLDER))
    app.config.from_mapping(DATA_FILE=str(DEFAULT_DATA_FILE))

    if test_config:
        app.config.update(test_config)

    # The store creates the JSON file (and its folder) if it does not exist yet.
    app.extensions["submission_store"] = SubmissionStore(app.config["DATA_FILE"])

    app.register_blueprint(main_blueprint)
    return app
