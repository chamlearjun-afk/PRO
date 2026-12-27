from flask import Blueprint, flash, jsonify, redirect, render_template, request, url_for
from models import db, Disruption, Room, Teacher
from services.auth_service import coordinator_required, get_current_actor
from services.data_readiness import build_data_readiness_report
from services.disruption_workflow import (
    create_and_analyze_disruption,
    preview_parse_disruption,
    solve_and_validate_disruption,
)
from services.impact_analyzer import analyze_impact
from services.input_validator import validate_disruption_input
from services.entity_resolver import resolve_entities
from services.version_service import get_active_version

disruption_bp = Blueprint("disruption", __name__)


@disruption_bp.route("/disruptions/new", methods=["GET"])
def new_disruption():
    teachers = Teacher.query.filter_by(is_active=True).order_by(Teacher.name).all()
    rooms = Room.query.filter_by(is_active=True).order_by(Room.name).all()
    return render_template("disruption.html", teachers=teachers, rooms=rooms)


@disruption_bp.route("/disruptions/<int:disruption_id>", methods=["GET"])
def view_disruption(disruption_id: int):
    d = Disruption.query.get_or_404(disruption_id)
    if d.status == "CLARIFICATION REQUIRED":
        teachers = Teacher.query.filter_by(is_active=True).order_by(Teacher.name).all()
        rooms = Room.query.filter_by(is_active=True).order_by(Room.name).all()
        resolution = resolve_entities(d.parsed_payload or {})
        return render_template(
            "clarification.html",
            disruption=d,
            teachers=teachers,
            rooms=rooms,
            ambiguities=resolution["ambiguities"],
        )
    return render_template("impact.html", disruption=d)


@disruption_bp.route("/disruptions/<int:disruption_id>/clarify", methods=["GET", "POST"])
@coordinator_required
def clarify_disruption(disruption_id: int):
    if request.method == "GET":
        return redirect(url_for("disruption.view_disruption", disruption_id=disruption_id))
    d = Disruption.query.get_or_404(disruption_id)
    confirmed_date = (request.form.get("confirmed_date") or "").strip() or None
    teacher_ids = [int(x) for x in request.form.getlist("teacher_ids") if x.isdigit()]
    room_ids = [int(x) for x in request.form.getlist("room_ids") if x.isdigit()]

    parsed = dict(d.parsed_payload or {})
    if teacher_ids or room_ids:
        parsed["clarification_needed"] = False
        parsed["clarification_reason"] = None

    resolution = resolve_entities(parsed)
    if teacher_ids:
        resolution["teachers"] = Teacher.query.filter(Teacher.id.in_(teacher_ids)).all()
        resolution["ambiguities"] = []
        resolution["has_ambiguity"] = False
        resolution["has_unknown"] = False
        resolution["unknown_names"] = []
    if room_ids:
        resolution["rooms"] = Room.query.filter(Room.id.in_(room_ids)).all()
        resolution["ambiguities"] = []
        resolution["has_ambiguity"] = False
        resolution["has_unknown"] = False
        resolution["unknown_names"] = []

    val = validate_disruption_input(parsed, resolution, confirmed_date_str=confirmed_date)
    if not val["is_valid"]:
        flash(" ".join(val["errors"] + val["clarifications"]), "warning")
        return redirect(url_for("disruption.view_disruption", disruption_id=d.id))

    t_ids = [t.id for t in resolution["teachers"]]
    r_ids = [r.id for r in resolution["rooms"]]
    if t_ids and r_ids:
        d.resource_type = "MULTIPLE"
        d.resource_ids = {"teachers": t_ids, "rooms": r_ids}
    elif t_ids:
        d.resource_type = "TEACHER"
        d.resource_ids = t_ids
    elif r_ids:
        d.resource_type = "LAB" if any(r.room_type == "LAB" for r in resolution["rooms"]) else "ROOM"
        d.resource_ids = r_ids

    d.target_date = val["target_date"]
    d.day_of_week = val["day_of_week"]
    d.start_time = val["start_time"]
    d.end_time = val["end_time"]
    d.clarification_prompt = None

    active_v = get_active_version()
    d.base_version_id = active_v.id
    d.readiness_report = build_data_readiness_report(
        active_v.id, t_ids, r_ids, d.start_time, d.end_time, d.target_date, d.day_of_week
    )
    d.impact_report = analyze_impact(
        active_v.id, t_ids, r_ids, d.start_time, d.end_time, d.target_date, d.day_of_week
    )
    d.status = "ANALYSING"
    db.session.commit()
    flash("Clarification confirmed and impact analysis completed.", "success")
    return redirect(url_for("disruption.view_disruption", disruption_id=d.id))


@disruption_bp.route("/api/disruptions/parse", methods=["POST"])
def api_parse():
    data = request.get_json(silent=True) or {}
    raw_text = (data.get("raw_text") or "").strip()
    confirmed_date = (data.get("confirmed_date") or "").strip() or None
    if not raw_text:
        return jsonify({"error": "raw_text is required."}), 400
    result = preview_parse_disruption(raw_text, confirmed_date=confirmed_date)
    return jsonify(result), 200


@disruption_bp.route("/api/disruptions", methods=["POST"])
@coordinator_required
def api_create_disruption():
    data = request.get_json(silent=True) or {}
    raw_text = (data.get("raw_text") or "").strip()
    if not raw_text:
        return jsonify({"error": "raw_text is required."}), 400

    result = create_and_analyze_disruption(
        raw_text=raw_text,
        confirmed_date=data.get("confirmed_date"),
        clarified_teacher_ids=data.get("clarified_teacher_ids"),
        clarified_room_ids=data.get("clarified_room_ids"),
        actor=get_current_actor(),
    )
    status_code = result.pop("status_code", 201)
    return jsonify(result), status_code


@disruption_bp.route("/api/disruptions/<int:disruption_id>", methods=["GET"])
def api_get_disruption(disruption_id: int):
    d = Disruption.query.get_or_404(disruption_id)
    return jsonify({
        "disruption": d.to_dict(),
        "proposals": [p.to_dict() for p in d.proposals],
    }), 200


@disruption_bp.route("/api/disruptions/<int:disruption_id>/impact", methods=["GET"])
def api_get_impact(disruption_id: int):
    d = Disruption.query.get_or_404(disruption_id)
    return jsonify({
        "disruption_id": d.id,
        "readiness_report": d.readiness_report,
        "impact_report": d.impact_report,
    }), 200


@disruption_bp.route("/api/disruptions/<int:disruption_id>/solve", methods=["POST"])
@coordinator_required
def api_solve_disruption(disruption_id: int):
    result = solve_and_validate_disruption(disruption_id, actor=get_current_actor())
    status_code = result.pop("status_code", 200)
    return jsonify(result), status_code
