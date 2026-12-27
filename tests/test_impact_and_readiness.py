from datetime import date, time
from models import Teacher
from services.data_readiness import build_data_readiness_report
from services.impact_analyzer import analyze_impact
from services.version_service import get_active_version


def test_official_example_impact_half_open_intervals(app):
    """
    Official example: 'Patil sir is on leave after 11.'
    10:00-11:00 SY-A DSA (Patil) must be UNAFFECTED (half-open interval).
    11:00-12:00 SY-B DSA (Patil, Room 302) must be DIRECTLY AFFECTED.
    """
    with app.app_context():
        v1 = get_active_version()
        patil = Teacher.query.filter_by(name="Patil").first()
        impact = analyze_impact(
            version_id=v1.id,
            disrupted_teacher_ids=[patil.id],
            disrupted_room_ids=[],
            start_t=time(11, 0),
            end_t=time(18, 0),
            target_date=date(2026, 12, 23),
        )
        assert impact["total_affected"] == 1
        affected = impact["directly_affected"][0]
        assert affected["class_name"] == "SY-B"
        assert affected["subject_name"] == "DSA"
        assert affected["start_time"] == "11:00"
        assert affected["end_time"] == "12:00"
        assert affected["room_name"] == "302"

        # Verify 10-11 SY-A DSA is unaffected
        unaffected_classes = {(u["class_name"], u["start_time"]) for u in impact["unaffected"]}
        assert ("SY-A", "10:00") in unaffected_classes


def test_data_readiness_reports_missing_qualification_not_unqualified(app):
    with app.app_context():
        v1 = get_active_version()
        patil = Teacher.query.filter_by(name="Patil").first()
        report = build_data_readiness_report(
            version_id=v1.id,
            disrupted_teacher_ids=[patil.id],
            disrupted_room_ids=[],
            start_t=time(11, 0),
            end_t=time(18, 0),
            target_date=date(2026, 12, 23),
            target_day="WED",
        )
        qual_check = next(c for c in report["checks"] if c["check"] == "Teacher Qualification Records")
        assert qual_check["status"] == "Missing"
        assert "not configured" in qual_check["detail"].lower()
