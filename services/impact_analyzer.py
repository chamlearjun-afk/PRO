from datetime import date, time
from models import TimetableEntry, Teacher, Room
from services.time_utils import intervals_overlap


def analyze_impact(
    version_id: int,
    disrupted_teacher_ids: list[int],
    disrupted_room_ids: list[int],
    start_t: time,
    end_t: time,
    target_date: date | None = None,
    target_day: str | None = None,
) -> dict:
    """
    Determine all timetable entries in version_id directly affected by the disruption,
    build an entity relationship impact summary, and preserve unaffected entries.
    """
    entries = (
        TimetableEntry.query.filter_by(version_id=version_id)
        .order_by(TimetableEntry.start_time, TimetableEntry.class_group_id)
        .all()
    )

    directly_affected = []
    unaffected = []
    affected_classes = set()
    affected_subjects = set()
    affected_teachers = set()
    affected_rooms = set()

    for entry in entries:
        overlaps = intervals_overlap(entry.start_time, entry.end_time, start_t, end_t)
        reasons = []
        if overlaps and entry.teacher_id in disrupted_teacher_ids:
            reasons.append(
                f"Teacher {entry.teacher.name} is unavailable {start_t.strftime('%H:%M')}–{end_t.strftime('%H:%M')}, "
                f"overlapping {entry.start_time.strftime('%H:%M')}–{entry.end_time.strftime('%H:%M')}."
            )
        if overlaps and entry.room_id in disrupted_room_ids:
            reasons.append(
                f"Room {entry.room.name} is unavailable {start_t.strftime('%H:%M')}–{end_t.strftime('%H:%M')}, "
                f"overlapping {entry.start_time.strftime('%H:%M')}–{entry.end_time.strftime('%H:%M')}."
            )

        if reasons:
            item = entry.to_dict()
            item["impact_category"] = "Directly affected"
            item["reason"] = " ".join(reasons)
            directly_affected.append(item)
            affected_classes.add(entry.class_group.name)
            affected_subjects.add(entry.subject.name)
            affected_teachers.add(entry.teacher.name)
            affected_rooms.add(entry.room.name)
        else:
            item = entry.to_dict()
            item["impact_category"] = "Unaffected"
            if not overlaps and (entry.teacher_id in disrupted_teacher_ids or entry.room_id in disrupted_room_ids):
                item["reason"] = (
                    f"Lecture time {entry.start_time.strftime('%H:%M')}–{entry.end_time.strftime('%H:%M')} "
                    f"does not overlap disrupted interval {start_t.strftime('%H:%M')}–{end_t.strftime('%H:%M')}."
                )
            else:
                item["reason"] = "Resource not part of this disruption."
            unaffected.append(item)

    # Build lightweight impact graph edges
    nodes = []
    edges = []
    for item in directly_affected:
        entry_node = f"entry_{item['id']}"
        nodes.append({"id": entry_node, "label": f"{item['class_name']} {item['subject_name']} ({item['start_time']}-{item['end_time']})", "type": "ENTRY"})
        if item["teacher_id"] in disrupted_teacher_ids:
            t_node = f"teacher_{item['teacher_id']}"
            nodes.append({"id": t_node, "label": item["teacher_name"], "type": "DISRUPTED_TEACHER"})
            edges.append({"from": t_node, "to": entry_node, "label": "teaches (unavailable)"})
        if item["room_id"] in disrupted_room_ids:
            r_node = f"room_{item['room_id']}"
            nodes.append({"id": r_node, "label": item["room_name"], "type": "DISRUPTED_ROOM"})
            edges.append({"from": r_node, "to": entry_node, "label": "assigned room (unavailable)"})

    return {
        "version_id": version_id,
        "total_entries": len(entries),
        "total_affected": len(directly_affected),
        "directly_affected": directly_affected,
        "unaffected": unaffected,
        "affected_classes": sorted(affected_classes),
        "affected_subjects": sorted(affected_subjects),
        "affected_teachers": sorted(affected_teachers),
        "affected_rooms": sorted(affected_rooms),
        "impact_graph": {
            "nodes": list({n["id"]: n for n in nodes}.values()),
            "edges": edges,
        },
    }
