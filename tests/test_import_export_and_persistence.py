from config import Config, _normalize_database_url
from app import create_app
from models import db, StudentNotice, TimetableVersion, Disruption
from services.approval_service import approve_proposal
from services.disruption_workflow import create_and_analyze_disruption, solve_and_validate_disruption
from services.import_export_service import (
    confirm_timetable_csv_import,
    export_timetable_csv,
    preview_timetable_csv,
)


def test_postgres_url_normalization():
    assert _normalize_database_url("postgres://user:pass@host:5432/db") == "postgresql+psycopg://user:pass@host:5432/db"
    assert _normalize_database_url("postgresql://user:pass@host:5432/db") == "postgresql+psycopg://user:pass@host:5432/db"


def test_csv_import_validation_and_export(app):
    with app.app_context():
        bad_csv = "class,subject,teacher,room,start_time,end_time\nSY-A,DSA,UnknownProf,301,10:00,11:00"
        prev_bad = preview_timetable_csv(bad_csv)
        assert prev_bad["ok"] is False
        assert len(prev_bad["errors"]) == 1

        good_csv = "class,subject,teacher,room,start_time,end_time\nSY-A,DSA,Patil,301,10:00,11:00\nSY-B,Maths,Joshi,302,12:00,13:00"
        prev_good = preview_timetable_csv(good_csv)
        assert prev_good["ok"] is True
        res = confirm_timetable_csv_import(good_csv)
        assert res["ok"] is True
        assert res["version"]["version_number"] == 2

        exported = export_timetable_csv()
        assert "SY-A,DSA,LECTURE,Patil,301,10:00,11:00" in exported


def test_persistence_across_restart(tmp_path):
    db_file = tmp_path / "persist_test.db"

    class FileConfig(Config):
        TESTING = True
        WTF_CSRF_ENABLED = False
        SQLALCHEMY_DATABASE_URI = f"sqlite:///{db_file}"

    app1 = create_app(FileConfig)
    with app1.app_context():
        # Qualify Deshmukh for DSA, solve and approve
        from models import Teacher, Subject, TeacherSubjectQualification
        deshmukh = Teacher.query.filter_by(name="Deshmukh").first()
        dsa = Subject.query.filter_by(name="DSA").first()
        db.session.add(TeacherSubjectQualification(teacher_id=deshmukh.id, subject_id=dsa.id, is_qualified=True))
        db.session.commit()

        d1 = create_and_analyze_disruption("Patil sir is on leave after 11.", confirmed_date="2026-12-23")
        s1 = solve_and_validate_disruption(d1["disruption"]["id"])
        assert approve_proposal(s1["proposals"][0]["id"])["ok"] is True

    # Simulate fresh application restart against the same database file
    app2 = create_app(FileConfig)
    with app2.app_context():
        versions = TimetableVersion.query.order_by(TimetableVersion.version_number).all()
        assert len(versions) == 2
        assert versions[-1].is_active is True
        assert StudentNotice.query.count() == 1
        assert Disruption.query.filter_by(status="APPROVED").count() == 1
