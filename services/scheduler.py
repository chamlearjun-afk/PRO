import time as pytime
from datetime import date, time
from models import TimetableEntry
from services.constraint_model import generate_candidates_for_entry
from services.solution_ranker import rank_solutions
from services.time_utils import intervals_overlap


def solve_disruption(
    version_id: int,
    disrupted_teacher_ids: list[int],
    disrupted_room_ids: list[int],
    start_t: time,
    end_t: time,
    target_date: date | None = None,
    target_day: str | None = None,
    max_nodes: int = 5000,
    time_limit_seconds: float = 5.0,
    max_options: int = 3,
) -> dict:
    """
    Deterministic backtracking constraint-search solver with forward pruning.
    Solves all affected timetable entries jointly so combined assignments never clash.
    """
    all_entries = (
        TimetableEntry.query.filter_by(version_id=version_id)
        .order_by(TimetableEntry.start_time, TimetableEntry.class_group_id)
        .all()
    )

    affected_entries = []
    unaffected_entries = []
    for entry in all_entries:
        overlaps = intervals_overlap(entry.start_time, entry.end_time, start_t, end_t)
        if overlaps and (entry.teacher_id in disrupted_teacher_ids or entry.room_id in disrupted_room_ids):
            affected_entries.append(entry)
        else:
            unaffected_entries.append(entry)

    if not affected_entries:
        return {
            "status": "NO_AFFECTED_ENTRIES",
            "proposals": [],
            "candidate_analysis": [],
            "search_incomplete": False,
            "nodes_explored": 0,
            "message": "No timetable entries in the active version are affected by this disruption.",
        }

    # Generate domains for each affected entry
    domain_infos = []
    candidate_analysis = []
    for entry in affected_entries:
        info = generate_candidates_for_entry(
            entry=entry,
            unaffected_entries=unaffected_entries,
            disrupted_teacher_ids=disrupted_teacher_ids,
            disrupted_room_ids=disrupted_room_ids,
            target_date=target_date,
            target_day=target_day,
        )
        domain_infos.append(info)
        candidate_analysis.append({
            "entry_id": entry.id,
            "class_name": entry.class_group.name,
            "subject_name": entry.subject.name,
            "time": f"{entry.start_time.strftime('%H:%M')}–{entry.end_time.strftime('%H:%M')}",
            "eligible_teachers": [
                {"id": c["teacher"].id, "name": c["teacher"].name, "reason": c["reason"]}
                for c in info["eligible_teachers"]
            ],
            "rejected_teachers": info["rejected_teachers"],
            "eligible_rooms": [
                {"id": c["room"].id, "name": c["room"].name, "reason": c["reason"]}
                for c in info["eligible_rooms"]
            ],
            "rejected_rooms": info["rejected_rooms"],
        })

    # Fail-fast if any affected entry has an empty teacher or room domain
    empty_domains = [
        d for d in domain_infos
        if not d["eligible_teachers"] or not d["eligible_rooms"]
    ]
    if empty_domains:
        reasons = []
        for d in empty_domains:
            e = d["entry"]
            if not d["eligible_teachers"]:
                reasons.append(
                    f"No eligible qualified and available teacher for {e.class_group.name} {e.subject.name} "
                    f"({e.start_time.strftime('%H:%M')}–{e.end_time.strftime('%H:%M')})."
                )
            if not d["eligible_rooms"]:
                reasons.append(
                    f"No eligible suitable and available room for {e.class_group.name} {e.subject.name} "
                    f"({e.start_time.strftime('%H:%M')}–{e.end_time.strftime('%H:%M')})."
                )
        return {
            "status": "NO_VALID_SOLUTION",
            "proposals": [],
            "candidate_analysis": candidate_analysis,
            "search_incomplete": False,
            "nodes_explored": 0,
            "message": " ".join(reasons),
        }

    # Order variables by smallest domain first (MRV heuristic, deterministic)
    indexed_domains = list(enumerate(domain_infos))
    indexed_domains.sort(
        key=lambda pair: (len(pair[1]["eligible_teachers"]) * len(pair[1]["eligible_rooms"]), pair[0])
    )

    valid_solutions = []
    nodes_explored = 0
    search_incomplete = False
    start_clock = pytime.monotonic()
    # Cap raw collected solutions before ranking so large spaces stay fast
    max_raw_solutions = 50

    current_assignments: list[dict | None] = [None] * len(domain_infos)

    def _conflicts_with_assigned(entry: TimetableEntry, teacher_id: int, room_id: int, assigned_indices: list[int]) -> bool:
        for idx in assigned_indices:
            prev = current_assignments[idx]
            if prev is None:
                continue
            prev_entry = domain_infos[idx]["entry"]
            if intervals_overlap(entry.start_time, entry.end_time, prev_entry.start_time, prev_entry.end_time):
                if prev["new_teacher_id"] == teacher_id:
                    return True
                if prev["new_room_id"] == room_id:
                    return True
        return False

    def backtrack(depth: int, assigned_indices: list[int]):
        nonlocal nodes_explored, search_incomplete

        if len(valid_solutions) >= max_raw_solutions:
            search_incomplete = True
            return

        if nodes_explored >= max_nodes or (pytime.monotonic() - start_clock) >= time_limit_seconds:
            search_incomplete = True
            return

        if depth == len(indexed_domains):
            changes = [current_assignments[i] for i in range(len(domain_infos))]
            explanation_parts = []
            for ch in changes:
                explanation_parts.append(
                    f"{ch['class_name']} {ch['subject_name']} ({ch['start_time']}–{ch['end_time']}): "
                    f"Teacher {ch['old_teacher_name']} → {ch['new_teacher_name']}, "
                    f"Room {ch['old_room_name']} → {ch['new_room_name']}. {ch['reason']}"
                )
            valid_solutions.append({
                "changes": changes,
                "explanation": " | ".join(explanation_parts),
            })
            return

        orig_idx, d_info = indexed_domains[depth]
        entry = d_info["entry"]

        for t_cand in d_info["eligible_teachers"]:
            for r_cand in d_info["eligible_rooms"]:
                nodes_explored += 1
                if nodes_explored > max_nodes or (pytime.monotonic() - start_clock) >= time_limit_seconds:
                    search_incomplete = True
                    return

                teacher = t_cand["teacher"]
                room = r_cand["room"]
                if _conflicts_with_assigned(entry, teacher.id, room.id, assigned_indices):
                    continue

                current_assignments[orig_idx] = {
                    "entry_id": entry.id,
                    "class_group_id": entry.class_group_id,
                    "class_name": entry.class_group.name,
                    "subject_id": entry.subject_id,
                    "subject_name": entry.subject.name,
                    "session_type": entry.session_type,
                    "start_time": entry.start_time.strftime("%H:%M"),
                    "end_time": entry.end_time.strftime("%H:%M"),
                    "date": target_date.isoformat() if target_date else None,
                    "old_teacher_id": entry.teacher_id,
                    "old_teacher_name": entry.teacher.name,
                    "new_teacher_id": teacher.id,
                    "new_teacher_name": teacher.name,
                    "old_room_id": entry.room_id,
                    "old_room_name": entry.room.name,
                    "new_room_id": room.id,
                    "new_room_name": room.name,
                    "reason": f"{t_cand['reason']} {r_cand['reason']}".strip(),
                }
                backtrack(depth + 1, assigned_indices + [orig_idx])
                current_assignments[orig_idx] = None

                if search_incomplete:
                    return

    backtrack(0, [])

    if not valid_solutions:
        if search_incomplete:
            return {
                "status": "SEARCH_INCOMPLETE",
                "proposals": [],
                "candidate_analysis": candidate_analysis,
                "search_incomplete": True,
                "nodes_explored": nodes_explored,
                "message": "Search limit reached; the result is incomplete.",
            }
        return {
            "status": "NO_VALID_SOLUTION",
            "proposals": [],
            "candidate_analysis": candidate_analysis,
            "search_incomplete": False,
            "nodes_explored": nodes_explored,
            "message": "All candidate combinations were exhausted without finding a conflict-free repair.",
        }

    affected_map = {e.id: e for e in affected_entries}
    ranked = rank_solutions(valid_solutions, affected_map, max_options=max_options)
    return {
        "status": "OPTIONS_AVAILABLE",
        "proposals": ranked,
        "candidate_analysis": candidate_analysis,
        "search_incomplete": search_incomplete,
        "nodes_explored": nodes_explored,
        "message": f"Generated {len(ranked)} valid repair option(s).",
    }
