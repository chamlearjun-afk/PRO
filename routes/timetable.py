from flask import Blueprint, jsonify, render_template, request
from models import ClassGroup, Room, Subject, Teacher, TimetableEntry, TimetableVersion
from services.time_utils import parse_time_str
from services.version_service import get_active_version, get_all_versions

timetable_bp = Blueprint("timetable", __name__)


def _filter_entries():
    version_id = request.args.get("version_id", type=int)
    active_v = get_active_version()
    if version_id:
        selected_v = TimetableVersion.query.get(version_id) or active_v
    else:
        selected_v = active_v

    if not selected_v:
        return None, []

    query = TimetableEntry.query.filter_by(version_id=selected_v.id)

    class_id = request.args.get("class_id", type=int)
    teacher_id = request.args.get("teacher_id", type=int)
    room_id = request.args.get("room_id", type=int)
    subject_id = request.args.get("subject_id", type=int)
    day_of_week = request.args.get("day_of_week", type=str)
    from_time = parse_time_str(request.args.get("from_time"))
    to_time = parse_time_str(request.args.get("to_time"))

    if class_id:
        query = query.filter(TimetableEntry.class_group_id == class_id)
    if teacher_id:
        query = query.filter(TimetableEntry.teacher_id == teacher_id)
    if room_id:
        query = query.filter(TimetableEntry.room_id == room_id)
    if subject_id:
        query = query.filter(TimetableEntry.subject_id == subject_id)
    if day_of_week:
        query = query.filter(TimetableEntry.day_of_week == day_of_week.upper())
    if from_time:
        query = query.filter(TimetableEntry.end_time > from_time)
    if to_time:
        query = query.filter(TimetableEntry.start_time < to_time)

    entries = query.order_by(TimetableEntry.start_time, TimetableEntry.class_group_id).all()
    return selected_v, entries


@timetable_bp.route("/timetable")
def explorer():
    selected_v, entries = _filter_entries()
    versions = get_all_versions()
    classes = ClassGroup.query.order_by(ClassGroup.name).all()
    teachers = Teacher.query.order_by(Teacher.name).all()
    rooms = Room.query.order_by(Room.name).all()
    subjects = Subject.query.order_by(Subject.name).all()
    time_slots = sorted({(e.start_time.strftime("%H:%M"), e.end_time.strftime("%H:%M")) for e in entries})

    return render_template(
        "timetable.html",
        selected_version=selected_v,
        versions=versions,
        entries=entries,
        classes=classes,
        teachers=teachers,
        rooms=rooms,
        subjects=subjects,
        time_slots=time_slots,
    )


@timetable_bp.route("/api/timetable")
def api_timetable():
    selected_v, entries = _filter_entries()
    return jsonify({
        "version": selected_v.to_dict() if selected_v else None,
        "entries": [e.to_dict() for e in entries],
    }), 200


@timetable_bp.route("/api/timetable/versions")
def api_versions():
    return jsonify([v.to_dict() for v in get_all_versions()]), 200
