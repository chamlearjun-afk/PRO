from datetime import time
from models import db, ClassGroup, Room, Subject, Teacher, TimetableEntry, StudentNotice, TimetableVersion
from services.repair_validator import validate_proposed_timetable
from services.simulation_service import simulate_repair
from services.version_service import get_active_version


def test_validator_catches_teacher_clash_and_unqualified_and_lab_violation(app):
    with app.app_context():
        v1 = get_active_version()
        sy_b_dsa = TimetableEntry.query.join(ClassGroup).join(Subject).filter(
            TimetableEntry.version_id == v1.id,
            ClassGroup.name == "SY-B",
            Subject.name == "DSA",
        ).first()
        kulkarni = Teacher.query.filter_by(name="Kulkarni").first()
        lab2 = Room.query.filter_by(name="Lab 2").first()

        # Assign Kulkarni (already teaching SY-A DBMS Lab at 11-12) and Lab 2 (already occupied)
        report = validate_proposed_timetable(
            base_version_id=v1.id,
            changes=[{
                "entry_id": sy_b_dsa.id,
                "new_teacher_id": kulkarni.id,
                "new_room_id": lab2.id,
            }],
        )
        assert report["overall_status"] == "FAIL"
        assert report["blocks_approval"] is True
        check_names = {f["check_name"] for f in report["findings"] if f["result"] == "FAIL"}
        assert "Teacher Conflict" in check_names
        assert "Room Conflict" in check_names


def test_validator_catches_lab_in_classroom_and_capacity_violation(app):
    with app.app_context():
        v1 = get_active_version()
        dbms_entry = TimetableEntry.query.join(Subject).filter(
            TimetableEntry.version_id == v1.id,
            Subject.name == "DBMS Lab",
        ).first()
        r303 = Room.query.filter_by(name="303").first()
        r303.capacity = 30
        dbms_entry.class_group.student_count = 60
        db.session.commit()

        report = validate_proposed_timetable(
            base_version_id=v1.id,
            changes=[{
                "entry_id": dbms_entry.id,
                "new_teacher_id": dbms_entry.teacher_id,
                "new_room_id": r303.id,
            }],
        )
        assert report["overall_status"] == "FAIL"
        failed_checks = {f["check_name"] for f in report["findings"] if f["result"] == "FAIL"}
        assert "Laboratory Suitability" in failed_checks
        assert "Room Capacity" in failed_checks


def test_simulation_does_not_persist_or_publish_notices(app, qualify_deshmukh_dsa):
    with app.app_context():
        v1 = get_active_version()
        sy_b_dsa = TimetableEntry.query.join(ClassGroup).join(Subject).filter(
            TimetableEntry.version_id == v1.id,
            ClassGroup.name == "SY-B",
            Subject.name == "DSA",
        ).first()
        deshmukh = Teacher.query.filter_by(name="Deshmukh").first()

        sim = simulate_repair(
            base_version_id=v1.id,
            changes=[{
                "entry_id": sy_b_dsa.id,
                "new_teacher_id": deshmukh.id,
                "new_room_id": sy_b_dsa.room_id,
            }],
        )
        assert sim["is_simulation"] is True
        assert sim["persisted"] is False
        assert sim["validation"]["overall_status"] == "PASS"
        assert TimetableVersion.query.count() == 1
        assert StudentNotice.query.count() == 0
