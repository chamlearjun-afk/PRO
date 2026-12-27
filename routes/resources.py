from flask import Blueprint, flash, jsonify, redirect, render_template, request, url_for
from models import (
    db,
    AuditLog,
    ClassGroup,
    Room,
    RoomAvailability,
    Subject,
    Teacher,
    TeacherAvailability,
    TeacherSubjectQualification,
)
from services.auth_service import coordinator_required, get_current_actor
from services.time_utils import parse_date_str, parse_time_str

resources_bp = Blueprint("resources", __name__)


def _gather_resources():
    teachers = Teacher.query.order_by(Teacher.name).all()
    subjects = Subject.query.order_by(Subject.name).all()
    classes = ClassGroup.query.order_by(ClassGroup.name).all()
    rooms = Room.query.order_by(Room.name).all()
    qualifications = TeacherSubjectQualification.query.all()
    teacher_avails = TeacherAvailability.query.order_by(TeacherAvailability.teacher_id, TeacherAvailability.start_time).all()
    room_avails = RoomAvailability.query.order_by(RoomAvailability.room_id, RoomAvailability.start_time).all()

    # Identify missing data explicitly
    missing_items = []
    for t in teachers:
        if not any(q.teacher_id == t.id for q in qualifications):
            missing_items.append(f"Teacher '{t.name}' has no subject qualification records configured.")
        if not any(a.teacher_id == t.id for a in teacher_avails):
            missing_items.append(f"Teacher '{t.name}' has no availability windows configured.")
    for r in rooms:
        if r.capacity is None:
            missing_items.append(f"Room '{r.name}' capacity is not configured.")
        if not any(a.room_id == r.id for a in room_avails):
            missing_items.append(f"Room '{r.name}' has no availability windows configured.")
    for c in classes:
        if c.student_count is None:
            missing_items.append(f"Class '{c.name}' student count is not configured.")

    return {
        "teachers": teachers,
        "subjects": subjects,
        "classes": classes,
        "rooms": rooms,
        "qualifications": qualifications,
        "teacher_avails": teacher_avails,
        "room_avails": room_avails,
        "missing_items": missing_items,
    }


@resources_bp.route("/resources")
def index():
    data = _gather_resources()
    return render_template("resources.html", **data)


@resources_bp.route("/api/resources")
def api_resources():
    data = _gather_resources()
    return jsonify({
        "teachers": [t.to_dict() for t in data["teachers"]],
        "subjects": [s.to_dict() for s in data["subjects"]],
        "classes": [c.to_dict() for c in data["classes"]],
        "rooms": [r.to_dict() for r in data["rooms"]],
        "qualifications": [q.to_dict() for q in data["qualifications"]],
        "teacher_availabilities": [a.to_dict() for a in data["teacher_avails"]],
        "room_availabilities": [a.to_dict() for a in data["room_avails"]],
        "missing_configuration": data["missing_items"],
    }), 200


@resources_bp.route("/resources/teacher", methods=["POST"])
@coordinator_required
def add_teacher():
    name = (request.form.get("name") or "").strip()
    short_code = (request.form.get("short_code") or "").strip() or None
    if not name:
        flash("Teacher name is required.", "danger")
        return redirect(url_for("resources.index"))
    if Teacher.query.filter_by(name=name).first():
        flash(f"Teacher '{name}' already exists.", "warning")
        return redirect(url_for("resources.index"))
    t = Teacher(name=name, short_code=short_code, is_active=True)
    db.session.add(t)
    db.session.add(AuditLog(event_type="RESOURCE_ADDED", entity_type="Teacher", actor=get_current_actor(), summary=f"Added teacher {name}."))
    db.session.commit()
    flash(f"Teacher '{name}' added.", "success")
    return redirect(url_for("resources.index"))


@resources_bp.route("/resources/qualification", methods=["POST"])
@coordinator_required
def add_qualification():
    teacher_id = request.form.get("teacher_id", type=int)
    subject_id = request.form.get("subject_id", type=int)
    is_qualified = request.form.get("is_qualified", "true").lower() == "true"
    notes = (request.form.get("notes") or "").strip() or None

    if not teacher_id or not subject_id:
        flash("Select both teacher and subject.", "danger")
        return redirect(url_for("resources.index"))

    existing = TeacherSubjectQualification.query.filter_by(teacher_id=teacher_id, subject_id=subject_id).first()
    if existing:
        existing.is_qualified = is_qualified
        existing.notes = notes
    else:
        db.session.add(TeacherSubjectQualification(teacher_id=teacher_id, subject_id=subject_id, is_qualified=is_qualified, notes=notes))
    db.session.add(AuditLog(event_type="QUALIFICATION_UPDATED", entity_type="TeacherSubjectQualification", actor=get_current_actor(), summary=f"Updated qualification for teacher_id={teacher_id}, subject_id={subject_id} -> {is_qualified}."))
    db.session.commit()
    flash("Qualification record saved.", "success")
    return redirect(url_for("resources.index"))


@resources_bp.route("/resources/teacher-availability", methods=["POST"])
@coordinator_required
def add_teacher_availability():
    teacher_id = request.form.get("teacher_id", type=int)
    start_t = parse_time_str(request.form.get("start_time"))
    end_t = parse_time_str(request.form.get("end_time"))
    status = (request.form.get("status") or "AVAILABLE").upper()
    specific_date = parse_date_str(request.form.get("specific_date"))
    reason = (request.form.get("reason") or "").strip() or None

    if not teacher_id or not start_t or not end_t or start_t >= end_t:
        flash("Valid teacher and time interval (start < end) are required.", "danger")
        return redirect(url_for("resources.index"))

    db.session.add(TeacherAvailability(
        teacher_id=teacher_id,
        specific_date=specific_date,
        start_time=start_t,
        end_time=end_t,
        status=status if status in {"AVAILABLE", "BLOCKED"} else "AVAILABLE",
        reason=reason,
    ))
    db.session.add(AuditLog(event_type="AVAILABILITY_UPDATED", entity_type="TeacherAvailability", actor=get_current_actor(), summary=f"Added {status} window for teacher_id={teacher_id} ({start_t.strftime('%H:%M')}-{end_t.strftime('%H:%M')})."))
    db.session.commit()
    flash("Teacher availability saved.", "success")
    return redirect(url_for("resources.index"))


@resources_bp.route("/resources/room-availability", methods=["POST"])
@coordinator_required
def add_room_availability():
    room_id = request.form.get("room_id", type=int)
    start_t = parse_time_str(request.form.get("start_time"))
    end_t = parse_time_str(request.form.get("end_time"))
    status = (request.form.get("status") or "AVAILABLE").upper()
    specific_date = parse_date_str(request.form.get("specific_date"))
    reason = (request.form.get("reason") or "").strip() or None

    if not room_id or not start_t or not end_t or start_t >= end_t:
        flash("Valid room and time interval (start < end) are required.", "danger")
        return redirect(url_for("resources.index"))

    db.session.add(RoomAvailability(
        room_id=room_id,
        specific_date=specific_date,
        start_time=start_t,
        end_time=end_t,
        status=status if status in {"AVAILABLE", "BLOCKED"} else "AVAILABLE",
        reason=reason,
    ))
    db.session.add(AuditLog(event_type="AVAILABILITY_UPDATED", entity_type="RoomAvailability", actor=get_current_actor(), summary=f"Added {status} window for room_id={room_id} ({start_t.strftime('%H:%M')}-{end_t.strftime('%H:%M')})."))
    db.session.commit()
    flash("Room availability saved.", "success")
    return redirect(url_for("resources.index"))
