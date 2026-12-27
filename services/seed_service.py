from datetime import time
from models import (
    db,
    Teacher,
    Subject,
    TeacherSubjectQualification,
    ClassGroup,
    Room,
    TeacherAvailability,
    RoomAvailability,
    TimetableVersion,
    TimetableEntry,
    AuditLog,
)


def seed_official_sample_data(force: bool = False) -> bool:
    """
    Seed the exact official AIgnite 2026 sample dataset.
    Never overwrites existing production records unless force=True (for isolated tests).
    """
    if not force and TimetableVersion.query.first() is not None:
        return False

    # Teachers
    patil = Teacher(name="Patil", short_code="PTL", is_active=True)
    kulkarni = Teacher(name="Kulkarni", short_code="KLK", is_active=True)
    joshi = Teacher(name="Joshi", short_code="JSH", is_active=True)
    deshmukh = Teacher(name="Deshmukh", short_code="DSM", is_active=True)
    db.session.add_all([patil, kulkarni, joshi, deshmukh])
    db.session.flush()

    # Subjects
    dsa = Subject(name="DSA", code="CS201", session_type="LECTURE", requires_lab=False)
    dbms_lab = Subject(
        name="DBMS Lab",
        code="CS202L",
        session_type="LAB",
        requires_lab=True,
        required_lab_type="DBMS",
    )
    maths = Subject(name="Maths", code="MA201", session_type="LECTURE", requires_lab=False)
    db.session.add_all([dsa, dbms_lab, maths])
    db.session.flush()

    # Qualifications established strictly by current official timetable assignments.
    # NOTE: Deshmukh's qualifications are intentionally NOT configured in the official sample.
    db.session.add_all([
        TeacherSubjectQualification(
            teacher_id=patil.id,
            subject_id=dsa.id,
            is_qualified=True,
            notes="Configured from official baseline timetable assignment.",
        ),
        TeacherSubjectQualification(
            teacher_id=kulkarni.id,
            subject_id=dbms_lab.id,
            is_qualified=True,
            notes="Configured from official baseline timetable assignment.",
        ),
        TeacherSubjectQualification(
            teacher_id=joshi.id,
            subject_id=maths.id,
            is_qualified=True,
            notes="Configured from official baseline timetable assignment.",
        ),
    ])

    # Class Groups (student_count intentionally unconfigured in official sample)
    sy_a = ClassGroup(name="SY-A", student_count=None)
    sy_b = ClassGroup(name="SY-B", student_count=None)
    db.session.add_all([sy_a, sy_b])
    db.session.flush()

    # Rooms (capacities intentionally unconfigured in official sample)
    r301 = Room(name="301", room_type="CLASSROOM", capacity=None, is_active=True)
    r302 = Room(name="302", room_type="CLASSROOM", capacity=None, is_active=True)
    r303 = Room(name="303", room_type="CLASSROOM", capacity=None, is_active=True)
    lab1 = Room(name="Lab 1", room_type="LAB", lab_type="General", capacity=None, is_active=True)
    lab2 = Room(name="Lab 2", room_type="LAB", lab_type="DBMS", capacity=None, is_active=True)
    db.session.add_all([r301, r302, r303, lab1, lab2])
    db.session.flush()

    # Teacher Availability (exact official sample)
    db.session.add_all([
        TeacherAvailability(
            teacher_id=joshi.id,
            day_of_week=None,
            start_time=time(10, 0),
            end_time=time(12, 0),
            status="AVAILABLE",
            reason="Official sample free window",
        ),
        TeacherAvailability(
            teacher_id=deshmukh.id,
            day_of_week=None,
            start_time=time(11, 0),
            end_time=time(13, 0),
            status="AVAILABLE",
            reason="Official sample free window",
        ),
        TeacherAvailability(
            teacher_id=kulkarni.id,
            day_of_week=None,
            start_time=time(12, 0),
            end_time=time(13, 0),
            status="AVAILABLE",
            reason="Official sample free window",
        ),
    ])

    # Room Availability (exact official sample)
    db.session.add_all([
        RoomAvailability(
            room_id=r303.id,
            day_of_week=None,
            start_time=time(10, 0),
            end_time=time(13, 0),
            status="AVAILABLE",
            reason="Official sample free window",
        ),
        RoomAvailability(
            room_id=lab1.id,
            day_of_week=None,
            start_time=time(12, 0),
            end_time=time(13, 0),
            status="AVAILABLE",
            reason="Official sample free window",
        ),
    ])

    # Timetable Version 1 (Official Baseline)
    v1 = TimetableVersion(
        version_number=1,
        parent_version_id=None,
        description="Official AIgnite 2026 Baseline Timetable",
        is_active=True,
        created_by="system",
    )
    db.session.add(v1)
    db.session.flush()

    # Timetable Entries (exact official sample)
    entries = [
        TimetableEntry(
            version_id=v1.id,
            class_group_id=sy_a.id,
            subject_id=dsa.id,
            teacher_id=patil.id,
            room_id=r301.id,
            day_of_week=None,
            start_time=time(10, 0),
            end_time=time(11, 0),
            session_type="LECTURE",
        ),
        TimetableEntry(
            version_id=v1.id,
            class_group_id=sy_a.id,
            subject_id=dbms_lab.id,
            teacher_id=kulkarni.id,
            room_id=lab2.id,
            day_of_week=None,
            start_time=time(11, 0),
            end_time=time(12, 0),
            session_type="LAB",
        ),
        TimetableEntry(
            version_id=v1.id,
            class_group_id=sy_b.id,
            subject_id=dsa.id,
            teacher_id=patil.id,
            room_id=r302.id,
            day_of_week=None,
            start_time=time(11, 0),
            end_time=time(12, 0),
            session_type="LECTURE",
        ),
        TimetableEntry(
            version_id=v1.id,
            class_group_id=sy_b.id,
            subject_id=maths.id,
            teacher_id=joshi.id,
            room_id=r302.id,
            day_of_week=None,
            start_time=time(12, 0),
            end_time=time(13, 0),
            session_type="LECTURE",
        ),
    ]
    db.session.add_all(entries)

    db.session.add(
        AuditLog(
            event_type="BASELINE_SEEDED",
            entity_type="TimetableVersion",
            entity_id=v1.id,
            actor="system",
            summary="Seeded Official AIgnite 2026 Baseline Timetable (Version 1).",
            details={"version_number": 1, "entry_count": 4},
        )
    )
    db.session.commit()
    return True
