from datetime import date, time
from models import Room, Teacher, TimetableEntry
from services.clash_detector import _entry_to_snapshot, detect_timetable_clashes


def validate_proposed_timetable(
    base_version_id: int,
    changes: list[dict],
    disrupted_teacher_ids: list[int] | None = None,
    disrupted_room_ids: list[int] | None = None,
    disruption_start: time | None = None,
    disruption_end: time | None = None,
    target_date: date | None = None,
    target_day: str | None = None,
) -> dict:
    """
    Independently validate a proposed repair against the COMPLETE timetable.
    Separates pre-existing baseline conflicts from conflicts in the proposed state.
    """
    entries = (
        TimetableEntry.query.filter_by(version_id=base_version_id)
        .order_by(TimetableEntry.start_time, TimetableEntry.class_group_id)
        .all()
    )

    # 1. Baseline check (without disruption or changes)
    baseline_snapshots = [_entry_to_snapshot(e) for e in entries]
    baseline_findings = detect_timetable_clashes(
        snapshots=baseline_snapshots,
        target_date=target_date,
        target_day=target_day,
    )
    baseline_failures = [f for f in baseline_findings if f["result"] == "FAIL"]

    # 2. Apply changes to build complete proposed snapshot
    changes_by_entry = {ch["entry_id"]: ch for ch in changes}
    proposed_snapshots = []
    for e in entries:
        snap = _entry_to_snapshot(e)
        ch = changes_by_entry.get(e.id)
        if ch:
            new_t = Teacher.query.get(ch["new_teacher_id"])
            new_r = Room.query.get(ch["new_room_id"])
            snap["teacher_changed"] = ch["new_teacher_id"] != e.teacher_id
            snap["room_changed"] = ch["new_room_id"] != e.room_id
            snap["is_changed"] = snap["teacher_changed"] or snap["room_changed"]
            snap["teacher_id"] = ch["new_teacher_id"]
            snap["teacher_name"] = new_t.name if new_t else ch.get("new_teacher_name", "Unknown")
            snap["room_id"] = ch["new_room_id"]
            snap["room_name"] = new_r.name if new_r else ch.get("new_room_name", "Unknown")
        proposed_snapshots.append(snap)

    proposed_findings = detect_timetable_clashes(
        snapshots=proposed_snapshots,
        disrupted_teacher_ids=disrupted_teacher_ids,
        disrupted_room_ids=disrupted_room_ids,
        disruption_start=disruption_start,
        disruption_end=disruption_end,
        target_date=target_date,
        target_day=target_day,
    )

    blocking_failures = [f for f in proposed_findings if f["blocks_approval"]]
    any_failures = [f for f in proposed_findings if f["result"] == "FAIL"]
    not_configured = [f for f in proposed_findings if f["result"] == "NOT CONFIGURED"]

    if blocking_failures or any_failures:
        overall_status = "FAIL"
    elif not_configured:
        # Non-blocking NOT CONFIGURED (like optional room capacity) still allows PASS if all hard constraints pass,
        # OR we report overall_status = 'PASS' with not_configured count noted.
        # However, if a changed entry had NOT CONFIGURED qualification/availability, blocks_approval is True -> FAIL.
        overall_status = "PASS"
    else:
        overall_status = "PASS"

    return {
        "overall_status": overall_status,
        "blocks_approval": len(blocking_failures) > 0,
        "findings": proposed_findings,
        "baseline_conflicts": baseline_failures,
        "has_baseline_conflicts": len(baseline_failures) > 0,
        "summary": {
            "pass_count": sum(1 for f in proposed_findings if f["result"] == "PASS"),
            "fail_count": len(any_failures),
            "not_configured_count": len(not_configured),
            "blocking_count": len(blocking_failures),
        },
    }
