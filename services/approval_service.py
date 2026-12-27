from datetime import datetime, timezone
from models import (
    db,
    AuditLog,
    Disruption,
    RepairProposal,
    RoomAvailability,
    TeacherAvailability,
    TimetableEntry,
    TimetableVersion,
)
from services.notice_generator import generate_notices_for_approval
from services.repair_validator import validate_proposed_timetable
from services.version_service import get_active_version


def _extract_disrupted_ids(disruption: Disruption) -> tuple[list[int], list[int]]:
    if not disruption.resource_ids:
        return [], []
    if isinstance(disruption.resource_ids, dict):
        return (
            disruption.resource_ids.get("teachers", []),
            disruption.resource_ids.get("rooms", []),
        )
    if disruption.resource_type == "TEACHER":
        return list(disruption.resource_ids), []
    if disruption.resource_type in {"ROOM", "LAB"}:
        return [], list(disruption.resource_ids)
    return [], []


def approve_proposal(proposal_id: int, actor: str = "coordinator") -> dict:
    """
    Safely approve a repair proposal inside a database transaction:
    - Checks proposal status (prevents duplicate approval / rejected / stale)
    - Verifies proposal.base_version_id matches current active version (optimistic concurrency)
    - Reruns independent validation
    - Creates new TimetableVersion with cloned + repaired entries
    - Persists blocked availability for disrupted resources
    - Marks stale proposals on old version
    - Generates student notices
    - Records audit log
    """
    proposal = RepairProposal.query.get(proposal_id)
    if not proposal:
        return {"ok": False, "error": "Repair proposal not found.", "status_code": 404}

    if proposal.status == "APPROVED":
        return {"ok": False, "error": "This proposal has already been approved.", "status_code": 409}
    if proposal.status == "REJECTED":
        return {"ok": False, "error": "This proposal was previously rejected.", "status_code": 409}
    if proposal.status == "STALE":
        return {"ok": False, "error": "This proposal is stale because the timetable has changed.", "status_code": 409}

    active_version = get_active_version()
    if not active_version:
        return {"ok": False, "error": "No active timetable version found.", "status_code": 400}

    if proposal.base_version_id != active_version.id:
        proposal.status = "STALE"
        db.session.commit()
        return {
            "ok": False,
            "error": (
                f"Stale proposal: built on Timetable v{proposal.base_version_id}, "
                f"but active version is v{active_version.version_number}."
            ),
            "status_code": 409,
        }

    disruption = proposal.disruption
    disrupted_teacher_ids, disrupted_room_ids = _extract_disrupted_ids(disruption)

    # Rerun independent validation immediately before commit
    validation = validate_proposed_timetable(
        base_version_id=active_version.id,
        changes=proposal.changes,
        disrupted_teacher_ids=disrupted_teacher_ids,
        disrupted_room_ids=disrupted_room_ids,
        disruption_start=disruption.start_time,
        disruption_end=disruption.end_time,
        target_date=disruption.target_date,
        target_day=disruption.day_of_week,
    )

    proposal.validation_status = validation["overall_status"]
    proposal.validation_report = validation

    if validation["blocks_approval"]:
        db.session.commit()
        return {
            "ok": False,
            "error": "Independent validation failed; approval is blocked.",
            "validation": validation,
            "status_code": 422,
        }

    try:
        # 1. Deactivate current version and create new version
        active_version.is_active = False
        new_version = TimetableVersion(
            version_number=active_version.version_number + 1,
            parent_version_id=active_version.id,
            disruption_id=disruption.id,
            description=f"Repair for Disruption #{disruption.id}: {disruption.raw_text[:120]}",
            is_active=True,
            created_by=actor,
        )
        db.session.add(new_version)
        db.session.flush()

        # 2. Clone all entries from active_version and apply changes
        changes_by_entry = {ch["entry_id"]: ch for ch in proposal.changes}
        old_entries = TimetableEntry.query.filter_by(version_id=active_version.id).all()
        for old_e in old_entries:
            ch = changes_by_entry.get(old_e.id)
            if ch:
                new_t_id = ch["new_teacher_id"]
                new_r_id = ch["new_room_id"]
                modified = (new_t_id != old_e.teacher_id) or (new_r_id != old_e.room_id) or old_e.is_modified_by_repair
            else:
                new_t_id = old_e.teacher_id
                new_r_id = old_e.room_id
                modified = old_e.is_modified_by_repair

            db.session.add(
                TimetableEntry(
                    version_id=new_version.id,
                    class_group_id=old_e.class_group_id,
                    subject_id=old_e.subject_id,
                    teacher_id=new_t_id,
                    room_id=new_r_id,
                    day_of_week=old_e.day_of_week,
                    specific_date=old_e.specific_date,
                    start_time=old_e.start_time,
                    end_time=old_e.end_time,
                    session_type=old_e.session_type,
                    is_modified_by_repair=modified,
                    source_entry_id=old_e.source_entry_id or old_e.id,
                )
            )

        # 3. Record blocked availability for disrupted resources so subsequent repairs respect it
        if disruption.start_time and disruption.end_time:
            for tid in disrupted_teacher_ids:
                db.session.add(
                    TeacherAvailability(
                        teacher_id=tid,
                        day_of_week=disruption.day_of_week,
                        specific_date=disruption.target_date,
                        start_time=disruption.start_time,
                        end_time=disruption.end_time,
                        status="BLOCKED",
                        reason=f"Disruption #{disruption.id}: {disruption.raw_text[:100]}",
                    )
                )
            for rid in disrupted_room_ids:
                db.session.add(
                    RoomAvailability(
                        room_id=rid,
                        day_of_week=disruption.day_of_week,
                        specific_date=disruption.target_date,
                        start_time=disruption.start_time,
                        end_time=disruption.end_time,
                        status="BLOCKED",
                        reason=f"Disruption #{disruption.id}: {disruption.raw_text[:100]}",
                    )
                )

        # 4. Update proposal & disruption statuses
        proposal.status = "APPROVED"
        proposal.approved_by = actor
        proposal.approved_at = datetime.now(timezone.utc)

        for sibling in disruption.proposals:
            if sibling.id != proposal.id and sibling.status == "PROPOSED":
                sibling.status = "REJECTED"

        # Mark any other open proposals on the old version as STALE
        stale_others = RepairProposal.query.filter(
            RepairProposal.base_version_id == active_version.id,
            RepairProposal.id != proposal.id,
            RepairProposal.status == "PROPOSED",
        ).all()
        for st in stale_others:
            st.status = "STALE"

        disruption.status = "APPROVED"

        # 5. Generate student notices
        notices = generate_notices_for_approval(disruption, proposal, new_version)

        # 6. Audit log
        db.session.add(
            AuditLog(
                event_type="REPAIR_APPROVED",
                entity_type="TimetableVersion",
                entity_id=new_version.id,
                actor=actor,
                summary=(
                    f"Approved Proposal #{proposal.id} for Disruption #{disruption.id}. "
                    f"Created Timetable v{new_version.version_number} and generated {len(notices)} notice(s)."
                ),
                details={
                    "disruption_id": disruption.id,
                    "proposal_id": proposal.id,
                    "from_version": active_version.version_number,
                    "to_version": new_version.version_number,
                    "changes": proposal.changes,
                },
            )
        )

        db.session.commit()
        return {
            "ok": True,
            "new_version": new_version.to_dict(),
            "notices": [n.to_dict() for n in notices],
            "status_code": 200,
        }
    except Exception as exc:
        db.session.rollback()
        return {"ok": False, "error": f"Transaction failed and rolled back: {exc}", "status_code": 500}


def reject_proposal(proposal_id: int, actor: str = "coordinator", reason: str | None = None) -> dict:
    proposal = RepairProposal.query.get(proposal_id)
    if not proposal:
        return {"ok": False, "error": "Repair proposal not found.", "status_code": 404}
    if proposal.status == "APPROVED":
        return {"ok": False, "error": "Cannot reject an already approved proposal.", "status_code": 409}

    proposal.status = "REJECTED"
    disruption = proposal.disruption
    remaining = [p for p in disruption.proposals if p.id != proposal.id and p.status == "PROPOSED"]
    if not remaining and disruption.status != "APPROVED":
        disruption.status = "REJECTED"

    db.session.add(
        AuditLog(
            event_type="REPAIR_REJECTED",
            entity_type="RepairProposal",
            entity_id=proposal.id,
            actor=actor,
            summary=f"Rejected Proposal #{proposal.id} for Disruption #{disruption.id}. {reason or ''}".strip(),
            details={"disruption_id": disruption.id, "proposal_id": proposal.id, "reason": reason},
        )
    )
    db.session.commit()
    return {"ok": True, "status_code": 200}
