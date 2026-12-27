from models import Disruption, RepairProposal, Room, Teacher, TimetableEntry
from services.repair_validator import validate_proposed_timetable


def simulate_repair(
    base_version_id: int,
    changes: list[dict],
    disruption: Disruption | None = None,
) -> dict:
    """
    Isolated What-If Simulation:
    Builds before-and-after timetable view and runs complete independent validation
    without modifying any database records, creating versions, or publishing notices.
    """
    entries = (
        TimetableEntry.query.filter_by(version_id=base_version_id)
        .order_by(TimetableEntry.start_time, TimetableEntry.class_group_id)
        .all()
    )

    changes_by_entry = {ch["entry_id"]: ch for ch in changes}
    before_rows = [e.to_dict() for e in entries]
    after_rows = []
    diff_rows = []

    for e in entries:
        row = e.to_dict()
        ch = changes_by_entry.get(e.id)
        if ch:
            new_t = Teacher.query.get(ch["new_teacher_id"])
            new_r = Room.query.get(ch["new_room_id"])
            row["teacher_id"] = ch["new_teacher_id"]
            row["teacher_name"] = new_t.name if new_t else ch.get("new_teacher_name", "Unknown")
            row["room_id"] = ch["new_room_id"]
            row["room_name"] = new_r.name if new_r else ch.get("new_room_name", "Unknown")
            row["simulated_change"] = True
            diff_rows.append({
                "entry_id": e.id,
                "class_name": e.class_group.name,
                "subject_name": e.subject.name,
                "time": f"{e.start_time.strftime('%H:%M')}–{e.end_time.strftime('%H:%M')}",
                "old_teacher": e.teacher.name,
                "new_teacher": row["teacher_name"],
                "old_room": e.room.name,
                "new_room": row["room_name"],
            })
        else:
            row["simulated_change"] = False
        after_rows.append(row)

    disrupted_teacher_ids = []
    disrupted_room_ids = []
    if disruption and disruption.resource_ids:
        if disruption.resource_type == "TEACHER":
            disrupted_teacher_ids = disruption.resource_ids
        elif disruption.resource_type in {"ROOM", "LAB"}:
            disrupted_room_ids = disruption.resource_ids
        elif disruption.resource_type == "MULTIPLE":
            # resource_ids may store {"teachers": [...], "rooms": [...]} or list
            if isinstance(disruption.resource_ids, dict):
                disrupted_teacher_ids = disruption.resource_ids.get("teachers", [])
                disrupted_room_ids = disruption.resource_ids.get("rooms", [])

    validation = validate_proposed_timetable(
        base_version_id=base_version_id,
        changes=changes,
        disrupted_teacher_ids=disrupted_teacher_ids,
        disrupted_room_ids=disrupted_room_ids,
        disruption_start=disruption.start_time if disruption else None,
        disruption_end=disruption.end_time if disruption else None,
        target_date=disruption.target_date if disruption else None,
        target_day=disruption.day_of_week if disruption else None,
    )

    return {
        "is_simulation": True,
        "persisted": False,
        "base_version_id": base_version_id,
        "before": before_rows,
        "after": after_rows,
        "diff": diff_rows,
        "validation": validation,
    }


def simulate_proposal_by_id(proposal_id: int) -> dict | None:
    proposal = RepairProposal.query.get(proposal_id)
    if not proposal:
        return None
    return simulate_repair(
        base_version_id=proposal.base_version_id,
        changes=proposal.changes,
        disruption=proposal.disruption,
    )
