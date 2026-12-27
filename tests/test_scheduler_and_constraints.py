from datetime import time
from models import (
    db,
    ClassGroup,
    Room,
    RoomAvailability,
    Subject,
    Teacher,
    TeacherAvailability,
    TeacherSubjectQualification,
    TimetableEntry,
)
from services.scheduler import solve_disruption
from services.version_service import get_active_version


def test_official_sample_no_invented_qualification(app):
    """
    Without configuring Deshmukh's DSA qualification, solver MUST NOT invent it
    and MUST return NO_VALID_SOLUTION.
    """
    with app.app_context():
        v1 = get_active_version()
        patil = Teacher.query.filter_by(name="Patil").first()
        res = solve_disruption(
            version_id=v1.id,
            disrupted_teacher_ids=[patil.id],
            disrupted_room_ids=[],
            start_t=time(11, 0),
            end_t=time(18, 0),
        )
        assert res["status"] == "NO_VALID_SOLUTION"
        assert res["proposals"] == []


def test_qualified_free_teacher_solves_official_example(app, qualify_deshmukh_dsa):
    """Once Deshmukh is explicitly qualified for DSA, solver picks Deshmukh for SY-B DSA 11-12."""
    with app.app_context():
        v1 = get_active_version()
        patil = Teacher.query.filter_by(name="Patil").first()
        res = solve_disruption(
            version_id=v1.id,
            disrupted_teacher_ids=[patil.id],
            disrupted_room_ids=[],
            start_t=time(11, 0),
            end_t=time(18, 0),
        )
        assert res["status"] == "OPTIONS_AVAILABLE"
        top = res["proposals"][0]
        assert top["changes"][0]["new_teacher_name"] == "Deshmukh"
        assert top["changes"][0]["new_room_name"] == "302"  # Preserves original room


def test_lab_never_assigned_to_classroom(app):
    """Lab 2 unavailable 11-12 -> DBMS Lab cannot be moved to Classroom 303; Lab 1 is only free 12-13 -> NO_VALID_SOLUTION."""
    with app.app_context():
        v1 = get_active_version()
        lab2 = Room.query.filter_by(name="Lab 2").first()
        res = solve_disruption(
            version_id=v1.id,
            disrupted_teacher_ids=[],
            disrupted_room_ids=[lab2.id],
            start_t=time(11, 0),
            end_t=time(12, 0),
        )
        assert res["status"] == "NO_VALID_SOLUTION"
        # Verify 303 was explicitly rejected for LAB requirement
        rejected_rooms = res["candidate_analysis"][0]["rejected_rooms"]
        r303_rej = next(r for r in rejected_rooms if r["name"] == "303")
        assert "LAB" in r303_rej["reason"]


def test_multiple_affected_lectures_solved_jointly(app):
    """If Room 302 is unavailable 11-13, both SY-B DSA (11-12) and SY-B Maths (12-13) move to Room 303 without conflict."""
    with app.app_context():
        v1 = get_active_version()
        r302 = Room.query.filter_by(name="302").first()
        res = solve_disruption(
            version_id=v1.id,
            disrupted_teacher_ids=[],
            disrupted_room_ids=[r302.id],
            start_t=time(11, 0),
            end_t=time(13, 0),
        )
        assert res["status"] == "OPTIONS_AVAILABLE"
        changes = res["proposals"][0]["changes"]
        assert len(changes) == 2
        assert all(ch["new_room_name"] == "303" for ch in changes)


def test_search_limit_reached_reports_incomplete(app, qualify_deshmukh_dsa):
    with app.app_context():
        v1 = get_active_version()
        patil = Teacher.query.filter_by(name="Patil").first()
        res = solve_disruption(
            version_id=v1.id,
            disrupted_teacher_ids=[patil.id],
            disrupted_room_ids=[],
            start_t=time(11, 0),
            end_t=time(18, 0),
            max_nodes=0,
        )
        assert res["status"] == "SEARCH_INCOMPLETE"
        assert res["search_incomplete"] is True
        assert "incomplete" in res["message"].lower()
