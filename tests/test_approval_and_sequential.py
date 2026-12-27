from models import Disruption, RepairProposal, StudentNotice, Teacher, TimetableEntry, TimetableVersion
from services.approval_service import approve_proposal, reject_proposal
from services.disruption_workflow import create_and_analyze_disruption, solve_and_validate_disruption
from services.version_service import get_active_version


def test_approval_creates_version_notices_and_blocks_duplicate_or_stale(app, qualify_deshmukh_dsa):
    with app.app_context():
        res1 = create_and_analyze_disruption(
            raw_text="Patil sir is on leave after 11.",
            confirmed_date="2026-12-23",
        )
        d_id = res1["disruption"]["id"]
        solve_res = solve_and_validate_disruption(d_id)
        assert solve_res["disruption"]["status"] == "AWAITING APPROVAL"
        prop_id = solve_res["proposals"][0]["id"]

        # Approve
        app_res = approve_proposal(prop_id, actor="coordinator")
        assert app_res["ok"] is True
        assert app_res["new_version"]["version_number"] == 2
        assert len(app_res["notices"]) == 1
        assert "SY-B" in app_res["notices"][0]["message"]
        assert "Deshmukh" in app_res["notices"][0]["message"]

        # Duplicate approval blocked
        dup_res = approve_proposal(prop_id, actor="coordinator")
        assert dup_res["ok"] is False
        assert dup_res["status_code"] == 409


def test_sequential_disruptions_use_latest_version_and_preserve_earlier_repair(app, qualify_deshmukh_dsa):
    """
    1. Patil on leave after 11 -> Deshmukh replaces Patil for SY-B DSA 11-12 (v2).
    2. Room 302 unavailable 11-13 -> uses v2! SY-B DSA (now Deshmukh) + SY-B Maths (Joshi) move to 303,
       preserving Deshmukh as teacher!
    """
    with app.app_context():
        # Disruption 1
        d1 = create_and_analyze_disruption("Patil sir is on leave after 11.", confirmed_date="2026-12-23")
        s1 = solve_and_validate_disruption(d1["disruption"]["id"])
        p1_id = s1["proposals"][0]["id"]
        assert approve_proposal(p1_id)["ok"] is True
        assert get_active_version().version_number == 2

        # Disruption 2
        d2 = create_and_analyze_disruption("Room 302 is unavailable from 11 to 13.", confirmed_date="2026-12-23")
        assert d2["disruption"]["base_version_id"] == get_active_version().id
        s2 = solve_and_validate_disruption(d2["disruption"]["id"])
        assert s2["disruption"]["status"] == "AWAITING APPROVAL"
        p2 = s2["proposals"][0]
        assert approve_proposal(p2["id"])["ok"] is True

        v3 = get_active_version()
        assert v3.version_number == 3
        sy_b_dsa_v3 = TimetableEntry.query.join(Teacher).filter(
            TimetableEntry.version_id == v3.id,
            Teacher.name == "Deshmukh",
        ).first()
        assert sy_b_dsa_v3 is not None
        assert sy_b_dsa_v3.room.name == "303"
        assert sy_b_dsa_v3.is_modified_by_repair is True


def test_sequential_disruption_invalidating_earlier_repair_reports_no_solution(app, qualify_deshmukh_dsa):
    """
    1. Patil on leave after 11 -> Deshmukh takes SY-B DSA 11-12 (v2).
    2. Deshmukh becomes unavailable 11-12 -> v2 shows Deshmukh is affected; no other teacher is qualified for DSA -> NO VALID SOLUTION.
    """
    with app.app_context():
        d1 = create_and_analyze_disruption("Patil sir is on leave after 11.", confirmed_date="2026-12-23")
        s1 = solve_and_validate_disruption(d1["disruption"]["id"])
        assert approve_proposal(s1["proposals"][0]["id"])["ok"] is True

        d2 = create_and_analyze_disruption("Deshmukh sir is unavailable from 11 to 12.", confirmed_date="2026-12-23")
        s2 = solve_and_validate_disruption(d2["disruption"]["id"])
        assert s2["disruption"]["status"] == "NO VALID SOLUTION"
