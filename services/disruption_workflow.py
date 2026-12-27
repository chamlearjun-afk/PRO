from flask import current_app
from models import db, AuditLog, Disruption, RepairProposal, Room, Teacher
from services.data_readiness import build_data_readiness_report
from services.disruption_parser import parse_disruption_text
from services.entity_resolver import resolve_entities
from services.impact_analyzer import analyze_impact
from services.input_validator import validate_disruption_input
from services.repair_validator import validate_proposed_timetable
from services.scheduler import solve_disruption
from services.time_utils import intervals_overlap
from services.version_service import get_active_version


def check_duplicate_disruption(
    resource_type: str,
    disrupted_teacher_ids: list[int],
    disrupted_room_ids: list[int],
    target_date,
    start_t,
    end_t,
    exclude_disruption_id: int | None = None,
) -> list[dict]:
    """Detect whether a newly entered disruption appears to duplicate an existing active incident."""
    if not target_date or not start_t or not end_t:
        return []
    active_statuses = {"RECEIVED", "CLARIFICATION REQUIRED", "ANALYSING", "OPTIONS AVAILABLE", "AWAITING APPROVAL", "APPROVED"}
    existing = Disruption.query.filter(
        Disruption.target_date == target_date,
        Disruption.status.in_(active_statuses),
    ).all()

    warnings = []
    for d in existing:
        if exclude_disruption_id and d.id == exclude_disruption_id:
            continue
        if not d.start_time or not d.end_time:
            continue
        if not intervals_overlap(d.start_time, d.end_time, start_t, end_t):
            continue
        d_t_ids = []
        d_r_ids = []
        if isinstance(d.resource_ids, dict):
            d_t_ids = d.resource_ids.get("teachers", [])
            d_r_ids = d.resource_ids.get("rooms", [])
        elif d.resource_type == "TEACHER" and isinstance(d.resource_ids, list):
            d_t_ids = d.resource_ids
        elif d.resource_type in {"ROOM", "LAB"} and isinstance(d.resource_ids, list):
            d_r_ids = d.resource_ids

        if set(d_t_ids) & set(disrupted_teacher_ids) or set(d_r_ids) & set(disrupted_room_ids):
            warnings.append({
                "disruption_id": d.id,
                "status": d.status,
                "raw_text": d.raw_text,
                "message": f"Overlaps with existing Disruption #{d.id} ({d.status}): '{d.raw_text}'.",
            })
    return warnings


def preview_parse_disruption(raw_text: str, confirmed_date: str | None = None) -> dict:
    known_teachers = [t.name for t in Teacher.query.filter_by(is_active=True).all()]
    known_rooms = [r.name for r in Room.query.filter_by(is_active=True).all()]

    parsed, source_mode = parse_disruption_text(
        raw_text=raw_text,
        known_teachers=known_teachers,
        known_rooms=known_rooms,
        api_key=current_app.config.get("GEMINI_API_KEY"),
        model_name=current_app.config.get("GEMINI_MODEL"),
    )
    resolution = resolve_entities(parsed)
    tz_name = current_app.config.get("INSTITUTION_TIMEZONE", "Asia/Kolkata")
    validation = validate_disruption_input(
        parsed_payload=parsed,
        resolution=resolution,
        confirmed_date_str=confirmed_date,
        tz_name=tz_name,
    )
    return {
        "raw_text": raw_text,
        "source_mode": source_mode,
        "parsed": parsed,
        "resolution": {
            "teachers": [t.to_dict() for t in resolution["teachers"]],
            "rooms": [r.to_dict() for r in resolution["rooms"]],
            "unknown_names": resolution["unknown_names"],
            "ambiguities": resolution["ambiguities"],
            "has_ambiguity": resolution["has_ambiguity"],
            "has_unknown": resolution["has_unknown"],
        },
        "validation": {
            "is_valid": validation["is_valid"],
            "errors": validation["errors"],
            "clarifications": validation["clarifications"],
            "date_missing": validation["date_missing"],
            "target_date": validation["target_date"].isoformat() if validation["target_date"] else None,
            "day_of_week": validation["day_of_week"],
            "start_time": validation["start_time"].strftime("%H:%M") if validation["start_time"] else None,
            "end_time": validation["end_time"].strftime("%H:%M") if validation["end_time"] else None,
        },
    }


def create_and_analyze_disruption(
    raw_text: str,
    confirmed_date: str | None = None,
    clarified_teacher_ids: list[int] | None = None,
    clarified_room_ids: list[int] | None = None,
    actor: str = "coordinator",
) -> dict:
    active_version = get_active_version()
    if not active_version:
        return {"ok": False, "error": "No active timetable version exists.", "status_code": 400}

    known_teachers = [t.name for t in Teacher.query.filter_by(is_active=True).all()]
    known_rooms = [r.name for r in Room.query.filter_by(is_active=True).all()]

    parsed, source_mode = parse_disruption_text(
        raw_text=raw_text,
        known_teachers=known_teachers,
        known_rooms=known_rooms,
        api_key=current_app.config.get("GEMINI_API_KEY"),
        model_name=current_app.config.get("GEMINI_MODEL"),
    )
    resolution = resolve_entities(parsed)

    # Apply explicit coordinator clarifications if provided
    if clarified_teacher_ids:
        resolution["teachers"] = Teacher.query.filter(Teacher.id.in_(clarified_teacher_ids)).all()
        resolution["ambiguities"] = [a for a in resolution["ambiguities"] if not any(c["type"] == "TEACHER" for c in a["candidates"])]
        resolution["has_ambiguity"] = len(resolution["ambiguities"]) > 0
    if clarified_room_ids:
        resolution["rooms"] = Room.query.filter(Room.id.in_(clarified_room_ids)).all()
        resolution["ambiguities"] = [a for a in resolution["ambiguities"] if not any(c["type"] == "ROOM" for c in a["candidates"])]
        resolution["has_ambiguity"] = len(resolution["ambiguities"]) > 0

    tz_name = current_app.config.get("INSTITUTION_TIMEZONE", "Asia/Kolkata")
    input_val = validate_disruption_input(
        parsed_payload=parsed,
        resolution=resolution,
        confirmed_date_str=confirmed_date,
        tz_name=tz_name,
    )

    t_ids = [t.id for t in resolution["teachers"]]
    r_ids = [r.id for r in resolution["rooms"]]

    if t_ids and r_ids:
        res_type = "MULTIPLE"
        res_ids_payload = {"teachers": t_ids, "rooms": r_ids}
    elif t_ids:
        res_type = "TEACHER"
        res_ids_payload = t_ids
    elif r_ids:
        res_type = "LAB" if any(r.room_type == "LAB" for r in resolution["rooms"]) else "ROOM"
        res_ids_payload = r_ids
    else:
        res_type = parsed.get("resource_type", "UNKNOWN")
        res_ids_payload = []

    disruption = Disruption(
        raw_text=raw_text,
        source_mode=source_mode,
        ai_confidence=parsed.get("confidence"),
        parsed_payload=parsed,
        resource_type=res_type,
        resource_ids=res_ids_payload,
        disruption_category=parsed.get("disruption_category"),
        target_date=input_val["target_date"],
        day_of_week=input_val["day_of_week"],
        start_time=input_val["start_time"],
        end_time=input_val["end_time"],
        is_full_day=bool(parsed.get("is_full_day")),
        status="RECEIVED",
        base_version_id=active_version.id,
        created_by=actor,
    )
    db.session.add(disruption)
    db.session.flush()

    if not input_val["is_valid"]:
        all_prompts = input_val["errors"] + input_val["clarifications"]
        disruption.status = "CLARIFICATION REQUIRED"
        disruption.clarification_prompt = " ".join(all_prompts)
        db.session.add(
            AuditLog(
                event_type="DISRUPTION_CLARIFICATION_REQUIRED",
                entity_type="Disruption",
                entity_id=disruption.id,
                actor=actor,
                summary=f"Disruption #{disruption.id} requires clarification: {disruption.clarification_prompt}",
            )
        )
        db.session.commit()
        return {
            "ok": True,
            "disruption": disruption.to_dict(),
            "duplicate_warnings": [],
            "ambiguities": resolution["ambiguities"],
            "date_missing": input_val["date_missing"],
            "status_code": 201,
        }

    # Check duplicate incident warning
    dup_warnings = check_duplicate_disruption(
        resource_type=res_type,
        disrupted_teacher_ids=t_ids,
        disrupted_room_ids=r_ids,
        target_date=input_val["target_date"],
        start_t=input_val["start_time"],
        end_t=input_val["end_time"],
        exclude_disruption_id=disruption.id,
    )

    # Run Data Readiness + Impact Analysis
    readiness = build_data_readiness_report(
        version_id=active_version.id,
        disrupted_teacher_ids=t_ids,
        disrupted_room_ids=r_ids,
        start_t=input_val["start_time"],
        end_t=input_val["end_time"],
        target_date=input_val["target_date"],
        target_day=input_val["day_of_week"],
    )
    impact = analyze_impact(
        version_id=active_version.id,
        disrupted_teacher_ids=t_ids,
        disrupted_room_ids=r_ids,
        start_t=input_val["start_time"],
        end_t=input_val["end_time"],
        target_date=input_val["target_date"],
        target_day=input_val["day_of_week"],
    )

    disruption.readiness_report = readiness
    disruption.impact_report = impact
    disruption.status = "ANALYSING"

    db.session.add(
        AuditLog(
            event_type="DISRUPTION_ANALYSED",
            entity_type="Disruption",
            entity_id=disruption.id,
            actor=actor,
            summary=f"Analysed Disruption #{disruption.id} on v{active_version.version_number}: {impact['total_affected']} lecture(s) affected.",
            details={"affected": impact["total_affected"], "duplicate_warnings": dup_warnings},
        )
    )
    db.session.commit()

    return {
        "ok": True,
        "disruption": disruption.to_dict(),
        "duplicate_warnings": dup_warnings,
        "ambiguities": [],
        "date_missing": False,
        "status_code": 201,
    }


def solve_and_validate_disruption(disruption_id: int, actor: str = "coordinator") -> dict:
    disruption = Disruption.query.get(disruption_id)
    if not disruption:
        return {"ok": False, "error": "Disruption not found.", "status_code": 404}
    if disruption.status == "CLARIFICATION REQUIRED":
        return {"ok": False, "error": "Resolve clarification before solving.", "status_code": 400}

    active_version = get_active_version()
    if not active_version:
        return {"ok": False, "error": "No active timetable version.", "status_code": 400}

    # Re-run impact on current active version so it is always fresh
    t_ids, r_ids = [], []
    if isinstance(disruption.resource_ids, dict):
        t_ids = disruption.resource_ids.get("teachers", [])
        r_ids = disruption.resource_ids.get("rooms", [])
    elif disruption.resource_type == "TEACHER" and isinstance(disruption.resource_ids, list):
        t_ids = disruption.resource_ids
    elif disruption.resource_type in {"ROOM", "LAB"} and isinstance(disruption.resource_ids, list):
        r_ids = disruption.resource_ids

    disruption.base_version_id = active_version.id
    disruption.impact_report = analyze_impact(
        version_id=active_version.id,
        disrupted_teacher_ids=t_ids,
        disrupted_room_ids=r_ids,
        start_t=disruption.start_time,
        end_t=disruption.end_time,
        target_date=disruption.target_date,
        target_day=disruption.day_of_week,
    )

    solve_res = solve_disruption(
        version_id=active_version.id,
        disrupted_teacher_ids=t_ids,
        disrupted_room_ids=r_ids,
        start_t=disruption.start_time,
        end_t=disruption.end_time,
        target_date=disruption.target_date,
        target_day=disruption.day_of_week,
        max_nodes=current_app.config.get("SOLVER_MAX_NODES", 5000),
        time_limit_seconds=current_app.config.get("SOLVER_TIME_LIMIT_SECONDS", 5.0),
    )

    # Clear previous unapproved proposals for this disruption before storing new ones
    RepairProposal.query.filter_by(disruption_id=disruption.id, status="PROPOSED").delete()

    created_proposals = []
    if solve_res["status"] == "OPTIONS_AVAILABLE":
        valid_count = 0
        for rank_idx, sol in enumerate(solve_res["proposals"], start=1):
            val_report = validate_proposed_timetable(
                base_version_id=active_version.id,
                changes=sol["changes"],
                disrupted_teacher_ids=t_ids,
                disrupted_room_ids=r_ids,
                disruption_start=disruption.start_time,
                disruption_end=disruption.end_time,
                target_date=disruption.target_date,
                target_day=disruption.day_of_week,
            )
            prop = RepairProposal(
                disruption_id=disruption.id,
                base_version_id=active_version.id,
                option_rank=rank_idx,
                changes=sol["changes"],
                score_tuple=sol["score_tuple"],
                explanation=sol["explanation"],
                validation_status=val_report["overall_status"],
                validation_report=val_report,
                status="PROPOSED",
            )
            db.session.add(prop)
            created_proposals.append(prop)
            if not val_report["blocks_approval"]:
                valid_count += 1

        disruption.status = "AWAITING APPROVAL" if valid_count > 0 else "VALIDATION FAILED"
    elif solve_res["status"] == "SEARCH_INCOMPLETE":
        disruption.status = "SEARCH INCOMPLETE"
    else:
        disruption.status = "NO VALID SOLUTION"

    db.session.add(
        AuditLog(
            event_type="DISRUPTION_SOLVED",
            entity_type="Disruption",
            entity_id=disruption.id,
            actor=actor,
            summary=f"Solver finished for Disruption #{disruption.id}: {disruption.status} ({len(created_proposals)} option(s)).",
            details={"solver_status": solve_res["status"], "nodes_explored": solve_res["nodes_explored"]},
        )
    )
    db.session.commit()

    return {
        "ok": True,
        "disruption": disruption.to_dict(),
        "solver": solve_res,
        "proposals": [p.to_dict() for p in created_proposals],
        "status_code": 200,
    }
