from datetime import date, time
from models import ClassGroup, Room, Subject, Teacher, TimetableEntry
from services.availability_service import (
    check_room_availability,
    check_teacher_availability,
    check_teacher_qualification,
)
from services.time_utils import intervals_overlap


def _entry_to_snapshot(entry: TimetableEntry) -> dict:
    return {
        "entry_id": entry.id,
        "class_group_id": entry.class_group_id,
        "class_name": entry.class_group.name,
        "subject_id": entry.subject_id,
        "subject_name": entry.subject.name,
        "teacher_id": entry.teacher_id,
        "teacher_name": entry.teacher.name,
        "room_id": entry.room_id,
        "room_name": entry.room.name,
        "start_time": entry.start_time,
        "end_time": entry.end_time,
        "session_type": entry.session_type,
        "is_changed": False,
        "teacher_changed": False,
        "room_changed": False,
    }


def detect_timetable_clashes(
    snapshots: list[dict],
    disrupted_teacher_ids: list[int] | None = None,
    disrupted_room_ids: list[int] | None = None,
    disruption_start: time | None = None,
    disruption_end: time | None = None,
    target_date: date | None = None,
    target_day: str | None = None,
) -> list[dict]:
    """
    Independent clash & constraint detector over a complete timetable snapshot.
    Returns a list of check findings with result in {'PASS', 'FAIL', 'NOT CONFIGURED'}.
    """
    disrupted_teacher_ids = disrupted_teacher_ids or []
    disrupted_room_ids = disrupted_room_ids or []
    findings = []

    # 1. Pairwise overlap checks: Teacher, Class, Room
    teacher_clashes = []
    class_clashes = []
    room_clashes = []

    n = len(snapshots)
    for i in range(n):
        for j in range(i + 1, n):
            a = snapshots[i]
            b = snapshots[j]
            if not intervals_overlap(a["start_time"], a["end_time"], b["start_time"], b["end_time"]):
                continue
            time_label = f"{a['start_time'].strftime('%H:%M')}–{a['end_time'].strftime('%H:%M')}"
            if a["teacher_id"] == b["teacher_id"]:
                teacher_clashes.append({
                    "check_name": "Teacher Conflict",
                    "result": "FAIL",
                    "affected_resource": a["teacher_name"],
                    "relevant_lecture": f"{a['class_name']} ({a['subject_name']}) & {b['class_name']} ({b['subject_name']}) at {time_label}",
                    "explanation": f"Teacher {a['teacher_name']} is double-booked in overlapping intervals.",
                    "blocks_approval": True,
                })
            if a["class_group_id"] == b["class_group_id"]:
                class_clashes.append({
                    "check_name": "Class Conflict",
                    "result": "FAIL",
                    "affected_resource": a["class_name"],
                    "relevant_lecture": f"{a['subject_name']} & {b['subject_name']} at {time_label}",
                    "explanation": f"Class {a['class_name']} has overlapping sessions.",
                    "blocks_approval": True,
                })
            if a["room_id"] == b["room_id"]:
                room_clashes.append({
                    "check_name": "Room Conflict",
                    "result": "FAIL",
                    "affected_resource": a["room_name"],
                    "relevant_lecture": f"{a['class_name']} ({a['subject_name']}) & {b['class_name']} ({b['subject_name']}) at {time_label}",
                    "explanation": f"Room {a['room_name']} is double-booked in overlapping intervals.",
                    "blocks_approval": True,
                })

    if not teacher_clashes:
        findings.append({
            "check_name": "Teacher Conflict",
            "result": "PASS",
            "affected_resource": "All Teachers",
            "relevant_lecture": "Complete Timetable",
            "explanation": "No overlapping teacher assignments detected.",
            "blocks_approval": False,
        })
    else:
        findings.extend(teacher_clashes)

    if not class_clashes:
        findings.append({
            "check_name": "Class Conflict",
            "result": "PASS",
            "affected_resource": "All Classes",
            "relevant_lecture": "Complete Timetable",
            "explanation": "No overlapping class assignments detected.",
            "blocks_approval": False,
        })
    else:
        findings.extend(class_clashes)

    if not room_clashes:
        findings.append({
            "check_name": "Room Conflict",
            "result": "PASS",
            "affected_resource": "All Rooms",
            "relevant_lecture": "Complete Timetable",
            "explanation": "No overlapping room assignments detected.",
            "blocks_approval": False,
        })
    else:
        findings.extend(room_clashes)

    # 2. Per-entry checks: Qualification, Disruption/Availability, Lab Suitability, Capacity
    for s in snapshots:
        lecture_label = f"{s['class_name']} — {s['subject_name']} ({s['start_time'].strftime('%H:%M')}–{s['end_time'].strftime('%H:%M')})"

        # Qualification
        q_status, q_reason = check_teacher_qualification(s["teacher_id"], s["subject_id"])
        if q_status == "QUALIFIED":
            findings.append({
                "check_name": "Teacher Qualification",
                "result": "PASS",
                "affected_resource": s["teacher_name"],
                "relevant_lecture": lecture_label,
                "explanation": q_reason,
                "blocks_approval": False,
            })
        elif q_status == "UNQUALIFIED":
            findings.append({
                "check_name": "Teacher Qualification",
                "result": "FAIL",
                "affected_resource": s["teacher_name"],
                "relevant_lecture": lecture_label,
                "explanation": q_reason,
                "blocks_approval": True,
            })
        else:
            findings.append({
                "check_name": "Teacher Qualification",
                "result": "NOT CONFIGURED",
                "affected_resource": s["teacher_name"],
                "relevant_lecture": lecture_label,
                "explanation": q_reason,
                "blocks_approval": bool(s["is_changed"]),
            })

        # Disrupted resource check
        if (
            disruption_start is not None
            and disruption_end is not None
            and intervals_overlap(s["start_time"], s["end_time"], disruption_start, disruption_end)
        ):
            if s["teacher_id"] in disrupted_teacher_ids:
                findings.append({
                    "check_name": "Teacher Availability (Disruption)",
                    "result": "FAIL",
                    "affected_resource": s["teacher_name"],
                    "relevant_lecture": lecture_label,
                    "explanation": f"Teacher {s['teacher_name']} is unavailable during this disrupted interval.",
                    "blocks_approval": True,
                })
            if s["room_id"] in disrupted_room_ids:
                findings.append({
                    "check_name": "Room Availability (Disruption)",
                    "result": "FAIL",
                    "affected_resource": s["room_name"],
                    "relevant_lecture": lecture_label,
                    "explanation": f"Room {s['room_name']} is unavailable during this disrupted interval.",
                    "blocks_approval": True,
                })

        # Availability check for changed teacher/room
        if s.get("teacher_changed"):
            ta_status, ta_reason = check_teacher_availability(
                teacher_id=s["teacher_id"],
                start_t=s["start_time"],
                end_t=s["end_time"],
                target_date=target_date,
                target_day=target_day,
                existing_entries=None,
            )
            findings.append({
                "check_name": "Replacement Teacher Availability",
                "result": "PASS" if ta_status == "AVAILABLE" else ("NOT CONFIGURED" if ta_status == "NOT_CONFIGURED" else "FAIL"),
                "affected_resource": s["teacher_name"],
                "relevant_lecture": lecture_label,
                "explanation": ta_reason,
                "blocks_approval": ta_status != "AVAILABLE",
            })

        if s.get("room_changed"):
            ra_status, ra_reason = check_room_availability(
                room_id=s["room_id"],
                start_t=s["start_time"],
                end_t=s["end_time"],
                target_date=target_date,
                target_day=target_day,
                existing_entries=None,
            )
            findings.append({
                "check_name": "Replacement Room Availability",
                "result": "PASS" if ra_status == "AVAILABLE" else ("NOT CONFIGURED" if ra_status == "NOT_CONFIGURED" else "FAIL"),
                "affected_resource": s["room_name"],
                "relevant_lecture": lecture_label,
                "explanation": ra_reason,
                "blocks_approval": ra_status != "AVAILABLE",
            })

        # Lab / Room Suitability
        subject = Subject.query.get(s["subject_id"])
        room = Room.query.get(s["room_id"])
        requires_lab = bool((subject and subject.requires_lab) or s["session_type"] == "LAB")
        if requires_lab:
            if not room or room.room_type != "LAB":
                findings.append({
                    "check_name": "Laboratory Suitability",
                    "result": "FAIL",
                    "affected_resource": s["room_name"],
                    "relevant_lecture": lecture_label,
                    "explanation": f"Practical/lab session assigned to non-laboratory room {s['room_name']}.",
                    "blocks_approval": True,
                })
            elif subject and subject.required_lab_type and room.lab_type and subject.required_lab_type.lower() != room.lab_type.lower():
                findings.append({
                    "check_name": "Laboratory Suitability",
                    "result": "FAIL",
                    "affected_resource": s["room_name"],
                    "relevant_lecture": lecture_label,
                    "explanation": f"Lab {room.name} ({room.lab_type}) does not match required lab type '{subject.required_lab_type}'.",
                    "blocks_approval": True,
                })
            else:
                findings.append({
                    "check_name": "Laboratory Suitability",
                    "result": "PASS",
                    "affected_resource": s["room_name"],
                    "relevant_lecture": lecture_label,
                    "explanation": f"Laboratory {s['room_name']} satisfies lab requirements.",
                    "blocks_approval": False,
                })
        else:
            findings.append({
                "check_name": "Room Suitability",
                "result": "PASS",
                "affected_resource": s["room_name"],
                "relevant_lecture": lecture_label,
                "explanation": f"Room {s['room_name']} ({room.room_type if room else 'UNKNOWN'}) is suitable for lecture.",
                "blocks_approval": False,
            })

        # Room Capacity
        cg = ClassGroup.query.get(s["class_group_id"])
        if cg and cg.student_count is not None and room and room.capacity is not None:
            if room.capacity < cg.student_count:
                findings.append({
                    "check_name": "Room Capacity",
                    "result": "FAIL",
                    "affected_resource": s["room_name"],
                    "relevant_lecture": lecture_label,
                    "explanation": f"Room capacity ({room.capacity}) is smaller than class size ({cg.student_count}).",
                    "blocks_approval": True,
                })
            else:
                findings.append({
                    "check_name": "Room Capacity",
                    "result": "PASS",
                    "affected_resource": s["room_name"],
                    "relevant_lecture": lecture_label,
                    "explanation": f"Room capacity ({room.capacity}) accommodates class size ({cg.student_count}).",
                    "blocks_approval": False,
                })
        else:
            findings.append({
                "check_name": "Room Capacity",
                "result": "NOT CONFIGURED",
                "affected_resource": s["room_name"],
                "relevant_lecture": lecture_label,
                "explanation": "Class size or room capacity is not configured.",
                "blocks_approval": False,
            })

    return findings
