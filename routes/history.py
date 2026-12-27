from flask import Blueprint, jsonify, render_template
from models import AuditLog
from services.history_service import get_disruption_history, get_repair_intelligence_report

history_bp = Blueprint("history", __name__)


@history_bp.route("/history")
def index():
    items = get_disruption_history()
    audits = AuditLog.query.order_by(AuditLog.created_at.desc()).limit(30).all()
    return render_template("history.html", items=items, audits=audits)


@history_bp.route("/api/history")
def api_history():
    return jsonify(get_disruption_history()), 200


@history_bp.route("/reports/disruption/<int:disruption_id>")
def intelligence_report(disruption_id: int):
    report = get_repair_intelligence_report(disruption_id)
    if not report:
        return render_template("errors/404.html"), 404
    return render_template("report.html", report=report)
