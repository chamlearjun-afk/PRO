from datetime import date, time
from models import (
    Teacher,
    Room,
    TeacherAvailability,
    RoomAvailability,
    TeacherSubjectQualification,
    TimetableEntry,
)
from services.time_utils import date_to_day_code, interval_contains, intervals_overlap


def _matches_day_or_date(record_day: str | None, record_date: date | None, target_date: date | None, target_day: str | None) -> bool:
    if record_date is not None:
        return target_date is not None and record_date == target_date
    if record_day is not None:
        eff_day = target_day or date_to_day_code(target_date)
        return eff_day is not None and record_day.upper() == eff_day.upper()
    # Neither specific_date nor day_of_week set -> applies to active schedule
    return True


def check_teacher_availability(
    teacher_id: int,
    start_t: time,
    end_t: time,
    target_date: date | None = None,
    target_day: str | None = None,
    existing_entries: list[TimetableEntry] | None = None,
) -> tuple[str, str]:
    """
    Returns (status, reason) where status is one of:
    'AVAILABLE', 'BLOCKED', 'CONFLICT', 'NOT_CONFIGURED'.
    Never treats unconfigured availability as free.
    """
    teacher = Teacher.query.get(teacher_id)
    if not teacher or not teacher.is_active:
        return "BLOCKED", "Teacher is inactive or does not exist."

    records = TeacherAvailability.query.filter_by(teacher_id=teacher_id).all()
    matching = [
        r for r in records
        if _matches_day_or_date(r.day_of_week, r.specific_date, target_date, target_day)
    ]

    # Check explicit BLOCKED intervals first
    for r in matching:
        if r.status == "BLOCKED" and intervals_overlap(r.start_time, r.end_time, start_t, end_t):
            return "BLOCKED", f"Teacher has a blocked interval {r.start_time.strftime('%H:%M')}–{r.end_time.strftime('%H:%M')} ({r.reason or 'Blocked'})."

    # Check timetable clashes
    if existing_entries is not None:
        for entry in existing_entries:
            if entry.teacher_id == teacher_id and intervals_overlap(entry.start_time, entry.end_time, start_t, end_t):
                return "CONFLICT", (
                    f"Teacher is already assigned to {entry.class_group.name} ({entry.subject.name}) "
                    f"from {entry.start_time.strftime('%H:%M')}–{entry.end_time.strftime('%H:%M')}."
                )

    # Check explicit AVAILABLE windows covering the ENTIRE interval
    avail_windows = [r for r in matching if r.status == "AVAILABLE"]
    if not avail_windows:
        return "NOT_CONFIGURED", f"Availability information is not configured for {teacher.name}."

    for r in avail_windows:
        if interval_contains(r.start_time, r.end_time, start_t, end_t):
            return "AVAILABLE", (
                f"Confirmed available {r.start_time.strftime('%H:%M')}–{r.end_time.strftime('%H:%M')}."
            )

    return "BLOCKED", (
        f"{teacher.name}'s configured availability does not cover the full interval "
        f"{start_t.strftime('%H:%M')}–{end_t.strftime('%H:%M')}."
    )


def check_room_availability(
    room_id: int,
    start_t: time,
    end_t: time,
    target_date: date | None = None,
    target_day: str | None = None,
    existing_entries: list[TimetableEntry] | None = None,
) -> tuple[str, str]:
    """
    Returns (status, reason) where status is one of:
    'AVAILABLE', 'BLOCKED', 'CONFLICT', 'NOT_CONFIGURED'.
    Never treats unconfigured room availability as free.
    """
    room = Room.query.get(room_id)
    if not room or not room.is_active:
        return "BLOCKED", "Room is inactive or does not exist."

    records = RoomAvailability.query.filter_by(room_id=room_id).all()
    matching = [
        r for r in records
        if _matches_day_or_date(r.day_of_week, r.specific_date, target_date, target_day)
    ]

    for r in matching:
        if r.status == "BLOCKED" and intervals_overlap(r.start_time, r.end_time, start_t, end_t):
            return "BLOCKED", f"Room has a blocked interval {r.start_time.strftime('%H:%M')}–{r.end_time.strftime('%H:%M')} ({r.reason or 'Blocked'})."

    if existing_entries is not None:
        for entry in existing_entries:
            if entry.room_id == room_id and intervals_overlap(entry.start_time, entry.end_time, start_t, end_t):
                return "CONFLICT", (
                    f"Room {room.name} is occupied by {entry.class_group.name} ({entry.subject.name}) "
                    f"from {entry.start_time.strftime('%H:%M')}–{entry.end_time.strftime('%H:%M')}."
                )

    avail_windows = [r for r in matching if r.status == "AVAILABLE"]
    if not avail_windows:
        return "NOT_CONFIGURED", f"Availability information is not configured for room {room.name}."

    for r in avail_windows:
        if interval_contains(r.start_time, r.end_time, start_t, end_t):
            return "AVAILABLE", (
                f"Confirmed available {r.start_time.strftime('%H:%M')}–{r.end_time.strftime('%H:%M')}."
            )

    return "BLOCKED", (
        f"Room {room.name}'s configured availability does not cover the full interval "
        f"{start_t.strftime('%H:%M')}–{end_t.strftime('%H:%M')}."
    )


def check_teacher_qualification(teacher_id: int, subject_id: int) -> tuple[str, str]:
    """
    Returns ('QUALIFIED', reason), ('UNQUALIFIED', reason), or ('NOT_CONFIGURED', reason).
    Never confuses missing qualification data with 'definitely unqualified'.
    """
    qual = TeacherSubjectQualification.query.filter_by(
        teacher_id=teacher_id,
        subject_id=subject_id,
    ).first()
    if qual is None:
        return "NOT_CONFIGURED", "Qualification information is not configured."
    if qual.is_qualified:
        return "QUALIFIED", "Confirmed qualified for subject."
    return "UNQUALIFIED", "Explicitly marked as not qualified for subject."
