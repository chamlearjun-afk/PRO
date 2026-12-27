from datetime import date, time
from models import (
    Teacher,
    Room,
    TeacherAvailability,
    RoomAvailability,
    TeacherSubjectQualification,
    TimetableEntry,
)
from services.time_utils import intervals_overlap


def build_data_readiness_report(
    version_id: int,
    disrupted_teacher_ids: list[int],
    disrupted_room_ids: list[int],
    start_t: time,
    end_t: time,
    target_date: date | None,
    target_day: str | None,
) -> dict:
    """
    Evaluate whether timetable, qualification, availability, room type, and capacity
    data are sufficiently complete before solving.
    Classifies findings as: Confirmed, Missing, Invalid, Conflicting, Not applicable.
    """
    checks = []
    entries = TimetableEntry.query.filter_by(version_id=version_id).all()

    # 1. Resource existence
    if disrupted_teacher_ids or disrupted_room_ids:
        checks.append({
            "check": "Disrupted Resource Existence",
            "status": "Confirmed",
            "detail": f"Resolved {len(disrupted_teacher_ids)} teacher(s) and {len(disrupted_room_ids)} room(s).",
        })
    else:
        checks.append({
            "check": "Disrupted Resource Existence",
            "status": "Missing",
            "detail": "No valid teacher or room resolved from disruption.",
        })

    # 2. Timetable entries affected
    affected = []
    for e in entries:
        if not intervals_overlap(e.start_time, e.end_time, start_t, end_t):
            continue
        if e.teacher_id in disrupted_teacher_ids or e.room_id in disrupted_room_ids:
            affected.append(e)

    if affected:
        checks.append({
            "check": "Affected Timetable Entries",
            "status": "Confirmed",
            "detail": f"Found {len(affected)} affected timetable entry/entries in active version.",
        })
    else:
        checks.append({
            "check": "Affected Timetable Entries",
            "status": "Not applicable",
            "detail": "No timetable entries in the active version overlap with the disrupted resource and interval.",
        })

    # 3. Date and interval validity
    if target_date is not None and start_t < end_t:
        checks.append({
            "check": "Date and Time Interval",
            "status": "Confirmed",
            "detail": f"Date {target_date.isoformat()}, interval {start_t.strftime('%H:%M')}–{end_t.strftime('%H:%M')}.",
        })
    else:
        checks.append({
            "check": "Date and Time Interval",
            "status": "Missing" if target_date is None else "Invalid",
            "detail": "Confirmed date or valid time interval is missing.",
        })

    # 4. Teacher qualifications for affected subjects
    all_teachers = Teacher.query.filter_by(is_active=True).all()
    affected_subject_ids = {e.subject_id for e in affected}
    missing_qual_pairs = []
    for subj_id in affected_subject_ids:
        for t in all_teachers:
            if t.id in disrupted_teacher_ids:
                continue
            q = TeacherSubjectQualification.query.filter_by(teacher_id=t.id, subject_id=subj_id).first()
            if q is None:
                missing_qual_pairs.append(f"{t.name}")
    if affected_subject_ids:
        if missing_qual_pairs:
            unique_names = sorted(set(missing_qual_pairs))
            checks.append({
                "check": "Teacher Qualification Records",
                "status": "Missing",
                "detail": f"Qualification information is not configured for candidate teacher(s): {', '.join(unique_names)}.",
            })
        else:
            checks.append({
                "check": "Teacher Qualification Records",
                "status": "Confirmed",
                "detail": "All candidate teachers have explicit qualification records for affected subjects.",
            })
    else:
        checks.append({
            "check": "Teacher Qualification Records",
            "status": "Not applicable",
            "detail": "No affected subjects require teacher qualification lookup.",
        })

    # 5. Teacher availability configuration
    teachers_without_avail = []
    for t in all_teachers:
        if t.id in disrupted_teacher_ids:
            continue
        if not TeacherAvailability.query.filter_by(teacher_id=t.id).first():
            teachers_without_avail.append(t.name)
    if teachers_without_avail:
        checks.append({
            "check": "Teacher Availability Configuration",
            "status": "Missing",
            "detail": f"Availability not configured for: {', '.join(teachers_without_avail)}.",
        })
    else:
        checks.append({
            "check": "Teacher Availability Configuration",
            "status": "Confirmed",
            "detail": "Availability windows configured for all candidate teachers.",
        })

    # 6. Room type & availability configuration
    all_rooms = Room.query.filter_by(is_active=True).all()
    rooms_without_avail = [
        r.name for r in all_rooms
        if r.id not in disrupted_room_ids and not RoomAvailability.query.filter_by(room_id=r.id).first()
    ]
    if rooms_without_avail:
        checks.append({
            "check": "Room Availability Configuration",
            "status": "Missing",
            "detail": f"Availability not configured for room(s): {', '.join(rooms_without_avail)}.",
        })
    else:
        checks.append({
            "check": "Room Availability Configuration",
            "status": "Confirmed",
            "detail": "Room availability configured for all non-disrupted rooms.",
        })

    # 7. Capacity configuration
    unconfigured_cap = [
        e.class_group.name for e in affected
        if e.class_group.student_count is None
    ]
    unconfigured_room_cap = [r.name for r in all_rooms if r.capacity is None]
    if unconfigured_cap or unconfigured_room_cap:
        checks.append({
            "check": "Room & Class Capacity",
            "status": "Missing",
            "detail": "Class size or room capacity is not configured for all entries; capacity checks will report NOT CONFIGURED where absent.",
        })
    else:
        checks.append({
            "check": "Room & Class Capacity",
            "status": "Confirmed",
            "detail": "Class sizes and room capacities are configured.",
        })

    has_blocking_missing = any(
        c["status"] in {"Invalid", "Conflicting"} for c in checks
    )
    missing_count = sum(1 for c in checks if c["status"] == "Missing")

    return {
        "checks": checks,
        "affected_count": len(affected),
        "missing_count": missing_count,
        "has_blocking_errors": has_blocking_missing,
    }
