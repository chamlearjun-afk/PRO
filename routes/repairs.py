from flask import Blueprint, jsonify, render_template, request
from models import Disruption, RepairProposal
from services.approval_service import approve_proposal, reject_proposal
from services.auth_service import coordinator_required, get_current_actor
from services.repair_validator import validate_proposed_timetable
from services.simulation_service import simulate_proposal_by_id

repairs_bp = Blueprint("repairs", __name__)


@repairs_bp.route("/disruptions/<int:disruption_id>/repairs")
def repair_studio(disruption_id: int):
    d = Disruption.query.get_or_404(disruption_id)
    return render_template("repair_options.html", disruption=d, proposals=d.proposals)


@repairs_bp.route("/disruptions/<int:disruption_id>/comparison")
def comparison(disruption_id: int):
    d = Disruption.query.get_or_404(disruption_id)
    return render_template("comparison.html", disruption=d, proposals=d.proposals)


@repairs_bp.route("/repairs/<int:proposal_id>/validate")
def validation_center(proposal_id: int):
    proposal = RepairProposal.query.get_or_404(proposal_id)
    d = proposal.disruption
    t_ids, r_ids = [], []
    if isinstance(d.resource_ids, dict):
        t_ids = d.resource_ids.get("teachers", [])
        r_ids = d.resource_ids.get("rooms", [])
    elif d.resource_type == "TEACHER" and isinstance(d.resource_ids, list):
        t_ids = d.resource_ids
    elif d.resource_type in {"ROOM", "LAB"} and isinstance(d.resource_ids, list):
        r_ids = d.resource_ids

    report = validate_proposed_timetable(
        base_version_id=proposal.base_version_id,
        changes=proposal.changes,
        disrupted_teacher_ids=t_ids,
        disrupted_room_ids=r_ids,
        disruption_start=d.start_time,
        disruption_end=d.end_time,
        target_date=d.target_date,
        target_day=d.day_of_week,
    )
    return render_template("validation.html", proposal=proposal, disruption=d, report=report)


@repairs_bp.route("/api/repairs/<int:proposal_id>/validate")
def api_validate(proposal_id: int):
    proposal = RepairProposal.query.get_or_404(proposal_id)
    d = proposal.disruption
    t_ids, r_ids = [], []
    if isinstance(d.resource_ids, dict):
        t_ids = d.resource_ids.get("teachers", [])
        r_ids = d.resource_ids.get("rooms", [])
    elif d.resource_type == "TEACHER" and isinstance(d.resource_ids, list):
        t_ids = d.resource_ids
    elif d.resource_type in {"ROOM", "LAB"} and isinstance(d.resource_ids, list):
        r_ids = d.resource_ids

    report = validate_proposed_timetable(
        base_version_id=proposal.base_version_id,
        changes=proposal.changes,
        disrupted_teacher_ids=t_ids,
        disrupted_room_ids=r_ids,
        disruption_start=d.start_time,
        disruption_end=d.end_time,
        target_date=d.target_date,
        target_day=d.day_of_week,
    )
    return jsonify(report), 200


@repairs_bp.route("/repairs/<int:proposal_id>/simulate")
def simulate_page(proposal_id: int):
    proposal = RepairProposal.query.get_or_404(proposal_id)
    sim = simulate_proposal_by_id(proposal_id)
    return render_template("simulation.html", proposal=proposal, disruption=proposal.disruption, sim=sim)


@repairs_bp.route("/api/repairs/<int:proposal_id>/simulate", methods=["POST"])
def api_simulate(proposal_id: int):
    sim = simulate_proposal_by_id(proposal_id)
    if sim is None:
        return jsonify({"error": "Proposal not found."}), 404
    return jsonify(sim), 200


@repairs_bp.route("/api/repairs/<int:proposal_id>/approve", methods=["POST"])
@coordinator_required
def api_approve(proposal_id: int):
    result = approve_proposal(proposal_id, actor=get_current_actor())
    status_code = result.pop("status_code", 200)
    return jsonify(result), status_code


@repairs_bp.route("/api/repairs/<int:proposal_id>/reject", methods=["POST"])
@coordinator_required
def api_reject(proposal_id: int):
    data = request.get_json(silent=True) or {}
    result = reject_proposal(proposal_id, actor=get_current_actor(), reason=data.get("reason"))
    status_code = result.pop("status_code", 200)
    return jsonify(result), status_code
