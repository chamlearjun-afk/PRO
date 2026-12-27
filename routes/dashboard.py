from flask import Blueprint, current_app, jsonify, redirect, render_template, request, session, url_for
from sqlalchemy import text
from models import (
    db,
    AuditLog,
    ClassGroup,
    Disruption,
    RepairProposal,
    Room,
    Subject,
    Teacher,
    TimetableEntry,
)
from services.auth_service import is_coordinator_authenticated
from services.version_service import get_active_version

dashboard_bp = Blueprint("dashboard", __name__)


def _compute_dashboard_metrics() -> dict:
    active_v = get_active_version()
    active_entries = (
        TimetableEntry.query.filter_by(version_id=active_v.id)
        .order_by(TimetableEntry.start_time, TimetableEntry.class_group_id)
        .all()
        if active_v else []
    )
    entry_count = len(active_entries)

    open_statuses = {"RECEIVED", "CLARIFICATION REQUIRED", "DATA INCOMPLETE", "ANALYSING", "OPTIONS AVAILABLE", "AWAITING APPROVAL", "VALIDATION FAILED"}
    open_disruptions = Disruption.query.filter(Disruption.status.in_(open_statuses)).count()
    pending_proposals = RepairProposal.query.filter_by(status="PROPOSED").count()
    approved_repairs = RepairProposal.query.filter_by(status="APPROVED").count()
    no_solution_cases = Disruption.query.filter(
        Disruption.status.in_(["NO VALID SOLUTION", "SEARCH INCOMPLETE"])
    ).count()

    lecture_count = sum(1 for e in active_entries if e.session_type == "LECTURE")
    lab_count = sum(1 for e in active_entries if e.session_type == "LAB")
    repaired_entry_count = sum(1 for e in active_entries if e.is_modified_by_repair)

    recent_changes = [
        a.to_dict()
        for a in AuditLog.query.order_by(AuditLog.created_at.desc()).limit(8).all()
    ]
    recent_disruptions = [
        d.to_dict()
        for d in Disruption.query.order_by(Disruption.created_at.desc()).limit(5).all()
    ]

    return {
        "total_classes": ClassGroup.query.count(),
        "total_teachers": Teacher.query.filter_by(is_active=True).count(),
        "total_subjects": Subject.query.count(),
        "total_rooms": Room.query.filter_by(room_type="CLASSROOM", is_active=True).count(),
        "total_laboratories": Room.query.filter_by(room_type="LAB", is_active=True).count(),
        "total_timetable_entries": entry_count,
        "current_version": active_v.to_dict() if active_v else None,
        "open_disruptions": open_disruptions,
        "pending_proposals": pending_proposals,
        "approved_repairs": approved_repairs,
        "no_solution_cases": no_solution_cases,
        "active_entries": [e.to_dict() for e in active_entries],
        "chart_data": {
            "lectures": lecture_count,
            "labs": lab_count,
            "baseline_entries": entry_count - repaired_entry_count,
            "repaired_entries": repaired_entry_count,
            "open_disruptions": open_disruptions,
            "approved_repairs": approved_repairs,
            "no_solution_cases": no_solution_cases,
        },
        "recent_changes": recent_changes,
        "recent_disruptions": recent_disruptions,
    }


@dashboard_bp.route("/health")
def health():
    try:
        db.session.execute(text("SELECT 1"))
        db_status = "connected"
    except Exception as exc:
        return jsonify({"status": "error", "app": "SchedResQ", "db": str(exc)}), 500
    return jsonify({"status": "ok", "app": "SchedResQ", "db": db_status}), 200


@dashboard_bp.route("/login", methods=["GET", "POST"])
def login():
    error = None
    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        password = request.form.get("password") or ""
        expected_user = current_app.config.get("COORDINATOR_USERNAME", "coordinator")
        expected_pass = current_app.config.get("COORDINATOR_PASSWORD", "schedresq-admin")
        if username == expected_user and password == expected_pass:
            session["coordinator_authenticated"] = True
            session["coordinator_username"] = username
            session.permanent = True
            next_url = request.args.get("next") or url_for("dashboard.index")
            return redirect(next_url)
        error = "Invalid coordinator credentials."
    return render_template("login.html", error=error, authenticated=is_coordinator_authenticated())


@dashboard_bp.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("dashboard.index"))


@dashboard_bp.route("/")
def index():
    metrics = _compute_dashboard_metrics()
    return render_template("dashboard.html", metrics=metrics)


@dashboard_bp.route("/api/dashboard")
def api_dashboard():
    return jsonify(_compute_dashboard_metrics()), 200
