"""Flask application factory for HealthTrack."""

from pathlib import Path
from flask import Flask, jsonify

from app.config import DEFAULT_DB_PATH
from app.db import close_db, init_db
from app.routes import api_bp


def create_app(test_config: dict | None = None) -> Flask:
    """Create and configure the HealthTrack Flask application."""
    app = Flask(__name__, static_folder="static", static_url_path="/static")
    app.config["DATABASE_PATH"] = str(DEFAULT_DB_PATH)
    app.config["JSON_SORT_KEYS"] = False

    if test_config:
        app.config.update(test_config)

    db_path = Path(app.config["DATABASE_PATH"])
    init_db(db_path)

    app.teardown_appcontext(close_db)
    app.register_blueprint(api_bp)

    @app.errorhandler(404)
    def handle_not_found(_err):
        return jsonify({"error": "Requested resource was not found."}), 404

    @app.errorhandler(405)
    def handle_method_not_allowed(_err):
        return jsonify({"error": "HTTP method not allowed for this endpoint."}), 405

    @app.errorhandler(500)
    def handle_internal_error(_err):
        return jsonify({"error": "An unexpected server error occurred."}), 500

    return app
