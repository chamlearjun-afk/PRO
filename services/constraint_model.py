from datetime import date
from models import Teacher, Room, TimetableEntry
from services.availability_service import (
    check_room_availability,
    check_teacher_availability,
    check_teacher_qualification,
)
from services.time_utils import intervals_overlap


def generate_candidates_for_entry(
    entry: TimetableEntry,
    unaffected_entries: list[TimetableEntry],
    disrupted_teacher_ids: list[int],
    disrupted_room_ids: list[int],
    target_date: date | None = None,
    target_day: str | None = None,
) -> dict:
    """
    Generate strictly valid candidate teachers and candidate rooms for a single affected entry,
    along with factual rejection reasons for every non-eligible resource.
    """
    all_teachers = Teacher.query.filter_by(is_active=True).order_by(Teacher.name).all()
    all_rooms = Room.query.filter_by(is_active=True).order_by(Room.name).all()

    eligible_teachers = []
    rejected_teachers = []

    for teacher in all_teachers:
        # Case 1: Original teacher is NOT disrupted -> keeping original teacher is eligible
        if teacher.id == entry.teacher_id and teacher.id not in disrupted_teacher_ids:
            eligible_teachers.append({
                "teacher": teacher,
                "is_original": True,
                "reason": f"Original teacher {teacher.name} is not disrupted and remains assigned.",
            })
            continue

        if teacher.id in disrupted_teacher_ids:
            rejected_teachers.append({
                "name": teacher.name,
                "reason": "Affected by active disruption.",
            })
            continue

        qual_status, qual_reason = check_teacher_qualification(teacher.id, entry.subject_id)
        if qual_status != "QUALIFIED":
            rejected_teachers.append({
                "name": teacher.name,
                "reason": qual_reason,
            })
            continue

        avail_status, avail_reason = check_teacher_availability(
            teacher_id=teacher.id,
            start_t=entry.start_time,
            end_t=entry.end_time,
            target_date=target_date,
            target_day=target_day,
            existing_entries=unaffected_entries,
        )
        if avail_status != "AVAILABLE":
            rejected_teachers.append({
                "name": teacher.name,
                "reason": avail_reason,
            })
            continue

        eligible_teachers.append({
            "teacher": teacher,
            "is_original": False,
            "reason": f"{teacher.name}: {qual_reason} {avail_reason}",
        })

    # Room candidates
    requires_lab = bool(entry.subject.requires_lab or entry.session_type == "LAB")
    req_lab_type = entry.subject.required_lab_type
    class_size = entry.class_group.student_count

    eligible_rooms = []
    rejected_rooms = []

    for room in all_rooms:
        # Keeping original room if not disrupted
        if room.id == entry.room_id and room.id not in disrupted_room_ids:
            # Still verify lab suitability and capacity
            if requires_lab and room.room_type != "LAB":
                rejected_rooms.append({
                    "name": room.name,
                    "reason": f"Room {room.name} is a {room.room_type}, unsuitable for LAB session.",
                })
                continue
            eligible_rooms.append({
                "room": room,
                "is_original": True,
                "reason": f"Original room {room.name} is not disrupted and remains assigned.",
            })
            continue

        if room.id in disrupted_room_ids:
            rejected_rooms.append({
                "name": room.name,
                "reason": "Affected by active disruption.",
            })
            continue

        # Lab / room type suitability
        if requires_lab and room.room_type != "LAB":
            rejected_rooms.append({
                "name": room.name,
                "reason": f"Room {room.name} is a CLASSROOM; practical/lab session requires a LAB.",
            })
            continue
        if requires_lab and req_lab_type and room.lab_type and room.lab_type.lower() != req_lab_type.lower():
            rejected_rooms.append({
                "name": room.name,
                "reason": f"Lab {room.name} has lab_type '{room.lab_type}', required '{req_lab_type}'.",
            })
            continue

        # Capacity check when both are configured
        if class_size is not None and room.capacity is not None and room.capacity < class_size:
            rejected_rooms.append({
                "name": room.name,
                "reason": f"Insufficient capacity ({room.capacity} < class size {class_size}).",
            })
            continue

        avail_status, avail_reason = check_room_availability(
            room_id=room.id,
            start_t=entry.start_time,
            end_t=entry.end_time,
            target_date=target_date,
            target_day=target_day,
            existing_entries=unaffected_entries,
        )
        if avail_status != "AVAILABLE":
            rejected_rooms.append({
                "name": room.name,
                "reason": avail_reason,
            })
            continue

        eligible_rooms.append({
            "room": room,
            "is_original": False,
            "reason": f"Room {room.name} ({room.room_type}): {avail_reason}",
        })

    # Order deterministically: original resource first, then alphabetically by name
    eligible_teachers.sort(key=lambda c: (0 if c["is_original"] else 1, c["teacher"].name))
    eligible_rooms.sort(key=lambda c: (0 if c["is_original"] else 1, c["room"].name))

    return {
        "entry": entry,
        "eligible_teachers": eligible_teachers,
        "rejected_teachers": rejected_teachers,
        "eligible_rooms": eligible_rooms,
        "rejected_rooms": rejected_rooms,
    }
