def compute_lexicographic_score(changes: list[dict], affected_entries_map: dict) -> tuple:
    """
    Lower score is better (lexicographic minimization):
    1. Number of changed timetable entries
    2. Number of previously repaired entries that are modified again (repair stability)
    3. Number of teacher changes
    4. Number of room changes
    5. Deterministic tie-breaker string
    """
    changed_entries = 0
    re_modified_repairs = 0
    teacher_changes = 0
    room_changes = 0
    tie_parts = []

    for ch in changes:
        t_changed = ch["new_teacher_id"] != ch["old_teacher_id"]
        r_changed = ch["new_room_id"] != ch["old_room_id"]
        if t_changed or r_changed:
            changed_entries += 1
            entry = affected_entries_map.get(ch["entry_id"])
            if entry and entry.is_modified_by_repair:
                re_modified_repairs += 1
        if t_changed:
            teacher_changes += 1
        if r_changed:
            room_changes += 1
        tie_parts.append(f"{ch['entry_id']}:{ch['new_teacher_name']}:{ch['new_room_name']}")

    return (
        changed_entries,
        re_modified_repairs,
        teacher_changes,
        room_changes,
        "|".join(tie_parts),
    )


def rank_solutions(solutions: list[dict], affected_entries_map: dict, max_options: int = 3) -> list[dict]:
    """Sort valid solutions deterministically by lexicographic score and return top max_options."""
    for sol in solutions:
        sol["score_tuple"] = list(compute_lexicographic_score(sol["changes"], affected_entries_map))

    solutions.sort(key=lambda s: tuple(s["score_tuple"]))
    return solutions[:max_options]
