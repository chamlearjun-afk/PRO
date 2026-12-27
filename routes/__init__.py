from routes.dashboard import dashboard_bp
from routes.timetable import timetable_bp
from routes.resources import resources_bp
from routes.disruption import disruption_bp
from routes.repairs import repairs_bp
from routes.notices import notices_bp
from routes.history import history_bp
from routes.import_export import import_export_bp


def register_blueprints(app):
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(timetable_bp)
    app.register_blueprint(resources_bp)
    app.register_blueprint(disruption_bp)
    app.register_blueprint(repairs_bp)
    app.register_blueprint(notices_bp)
    app.register_blueprint(history_bp)
    app.register_blueprint(import_export_bp)
