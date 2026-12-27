from services.disruption_parser import parse_disruption_text
from services.entity_resolver import resolve_entities
from services.input_validator import validate_disruption_input


KNOWN_TEACHERS = ["Patil", "Kulkarni", "Joshi", "Deshmukh"]
KNOWN_ROOMS = ["301", "302", "303", "Lab 1", "Lab 2"]


def test_parse_teacher_after_time(app):
    with app.app_context():
        parsed, mode = parse_disruption_text(
            "Patil sir is on leave after 11.",
            KNOWN_TEACHERS,
            KNOWN_ROOMS,
        )
        assert mode == "DETERMINISTIC_FALLBACK"
        assert parsed["resource_type"] == "TEACHER"
        assert parsed["resource_names"] == ["Patil"]
        assert parsed["start_time"] == "11:00"
        assert parsed["end_time"] == "18:00"
        assert parsed["disruption_category"] == "TEACHER_UNAVAILABLE_AFTER"

        res = resolve_entities(parsed)
        val = validate_disruption_input(parsed, res)
        assert val["date_missing"] is True
        assert not val["is_valid"]  # Missing date must require confirmation

        val_with_date = validate_disruption_input(parsed, res, confirmed_date_str="2026-12-23")
        assert val_with_date["is_valid"] is True
        assert val_with_date["target_date"].isoformat() == "2026-12-23"


def test_parse_teacher_absent_today_and_spelling_variations(app):
    with app.app_context():
        parsed, _ = parse_disruption_text(
            "Patil sir is abscent today",
            KNOWN_TEACHERS,
            KNOWN_ROOMS,
        )
        assert parsed["is_full_day"] is True
        assert parsed["date"] == "TODAY"
        res = resolve_entities(parsed)
        val = validate_disruption_input(parsed, res)
        assert val["is_valid"] is True


def test_parse_room_and_lab_unavailable(app):
    with app.app_context():
        p_room, _ = parse_disruption_text("Room 302 is unavailble today.", KNOWN_TEACHERS, KNOWN_ROOMS)
        assert p_room["resource_type"] == "ROOM"
        assert p_room["resource_names"] == ["302"]

        p_lab, _ = parse_disruption_text("Lab 2 is unavailable from 10 to 12 today.", KNOWN_TEACHERS, KNOWN_ROOMS)
        assert p_lab["resource_type"] == "LAB"
        assert p_lab["resource_names"] == ["Lab 2"]
        assert p_lab["start_time"] == "10:00"
        assert p_lab["end_time"] == "12:00"


def test_parse_ambiguous_laboratory(app):
    with app.app_context():
        parsed, _ = parse_disruption_text("The laboratory is closed today.", KNOWN_TEACHERS, KNOWN_ROOMS)
        res = resolve_entities(parsed)
        assert res["has_ambiguity"] is True
        assert len(res["ambiguities"][0]["candidates"]) == 2


def test_parse_invalid_time_and_unknown_resource(app):
    with app.app_context():
        p_bad_time, _ = parse_disruption_text("Patil is unavailable from 14 to 11 today.", KNOWN_TEACHERS, KNOWN_ROOMS)
        assert p_bad_time["clarification_needed"] is True

        p_unknown, _ = parse_disruption_text("Sharma sir is absent today.", KNOWN_TEACHERS, KNOWN_ROOMS)
        res = resolve_entities(p_unknown)
        assert res["has_unknown"] is True
        assert "Sharma" in res["unknown_names"]
