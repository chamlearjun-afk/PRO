from flask import Blueprint, Response, jsonify, render_template, request
from services.auth_service import coordinator_required, get_current_actor
from services.import_export_service import (
    confirm_timetable_csv_import,
    export_history_csv,
    export_timetable_csv,
    preview_timetable_csv,
)

import_export_bp = Blueprint("import_export", __name__)


@import_export_bp.route("/import-export")
def index():
    return render_template("import_export.html")


@import_export_bp.route("/api/import/preview", methods=["POST"])
@coordinator_required
def api_import_preview():
    csv_text = None
    if "file" in request.files:
        f = request.files["file"]
        csv_text = f.read().decode("utf-8-sig", errors="replace")
    else:
        data = request.get_json(silent=True) or {}
        csv_text = data.get("csv_text")

    if not csv_text:
        return jsonify({"ok": False, "error": "CSV file or csv_text is required."}), 400
    result = preview_timetable_csv(csv_text)
    return jsonify(result), 200


@import_export_bp.route("/api/import/confirm", methods=["POST"])
@coordinator_required
def api_import_confirm():
    data = request.get_json(silent=True) or {}
    csv_text = data.get("csv_text")
    if not csv_text:
        return jsonify({"ok": False, "error": "csv_text is required."}), 400
    result = confirm_timetable_csv_import(csv_text, actor=get_current_actor())
    return jsonify(result), 200 if result.get("ok") else 400


@import_export_bp.route("/api/export/timetable")
def api_export_timetable():
    version_id = request.args.get("version_id", type=int)
    csv_data = export_timetable_csv(version_id=version_id)
    return Response(
        csv_data,
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=schedresq_timetable.csv"},
    )


@import_export_bp.route("/api/export/history")
def api_export_history():
    csv_data = export_history_csv()
    return Response(
        csv_data,
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=schedresq_disruption_history.csv"},
    )
