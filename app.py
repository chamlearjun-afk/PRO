import os
import sys
import tempfile

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from flask import Flask, jsonify, render_template, request
from flask_wtf.csrf import CSRFProtect
from config import Config
from models import db, migrate
from routes import register_blueprints
from services.auth_service import is_coordinator_authenticated
from services.seed_service import seed_official_sample_data
from services.version_service import get_active_version

csrf = CSRFProtect()


def create_app(config_class=Config):
    kwargs = {}
    if os.environ.get("VERCEL"):
        tmp_inst = os.path.join(tempfile.gettempdir(), "schedresq_instance")
        os.makedirs(tmp_inst, exist_ok=True)
        kwargs["instance_path"] = tmp_inst
    app = Flask(__name__, **kwargs)
    app.config.from_object(config_class)

    db.init_app(app)
    migrate.init_app(app, db)
    csrf.init_app(app)

    register_blueprints(app)

    @app.context_processor
    def inject_globals():
        active_v = get_active_version()
        return {
            "app_name": app.config.get("APP_NAME", "SchedResQ"),
            "app_full_name": app.config.get("APP_FULL_NAME", "Intelligent Timetable Recovery and Optimization System"),
            "app_tagline": app.config.get("APP_TAGLINE", "Understand. Analyse. Repair. Verify."),
            "is_coordinator": is_coordinator_authenticated(),
            "gemini_configured": bool(app.config.get("GEMINI_API_KEY")),
            "active_version_number": active_v.version_number if active_v else None,
        }

    @app.errorhandler(403)
    def forbidden(err):
        if request.path.startswith("/api/"):
            return jsonify({"error": "Forbidden"}), 403
        return render_template("errors/403.html"), 403

    @app.errorhandler(404)
    def not_found(err):
        if request.path.startswith("/api/"):
            return jsonify({"error": "Resource not found"}), 404
        return render_template("errors/404.html"), 404

    @app.errorhandler(500)
    def server_error(err):
        app.logger.exception("Unhandled 500 error: %s", err)
        if request.path.startswith("/api/"):
            return jsonify({"error": "Internal server error"}), 500
        return render_template("errors/500.html"), 500

    with app.app_context():
        db.create_all()
        seed_official_sample_data()

    return app


app = create_app()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=app.config.get("DEBUG", False))
