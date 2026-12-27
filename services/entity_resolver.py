from models import Teacher, Room


def resolve_entities(parsed_payload: dict) -> dict:
    """
    Resolve extracted resource_names against actual database Teacher and Room records.
    Detects unknown resources and ambiguous matches (e.g. 'lab' when multiple labs exist,
    or duplicate surname matches).
    """
    resource_type = parsed_payload.get("resource_type", "UNKNOWN")
    names = parsed_payload.get("resource_names") or []

    all_teachers = Teacher.query.filter_by(is_active=True).all()
    all_rooms = Room.query.filter_by(is_active=True).all()

    resolved_teachers = []
    resolved_rooms = []
    unknown_names = []
    ambiguities = []

    for name in names:
        clean = name.strip()
        lower = clean.lower()

        # Generic "lab" when multiple labs exist
        if lower in {"lab", "laboratory"}:
            labs = [r for r in all_rooms if r.room_type == "LAB"]
            if len(labs) > 1:
                ambiguities.append(
                    {
                        "token": clean,
                        "reason": f"Multiple laboratories exist ({', '.join(l.name for l in labs)}). Please specify which laboratory is affected.",
                        "candidates": [{"type": "ROOM", "id": l.id, "name": l.name} for l in labs],
                    }
                )
                continue
            elif len(labs) == 1:
                resolved_rooms.append(labs[0])
                continue
            else:
                unknown_names.append(clean)
                continue

        # Exact match first
        t_exact = [t for t in all_teachers if t.name.lower() == lower]
        r_exact = [r for r in all_rooms if r.name.lower() == lower]

        if len(t_exact) == 1 and not r_exact:
            resolved_teachers.append(t_exact[0])
            continue
        if len(r_exact) == 1 and not t_exact:
            resolved_rooms.append(r_exact[0])
            continue

        # Partial / surname match
        t_partial = [t for t in all_teachers if lower in t.name.lower()] if resource_type in {"TEACHER", "MULTIPLE", "UNKNOWN"} else []
        r_partial = [r for r in all_rooms if lower in r.name.lower()] if resource_type in {"ROOM", "LAB", "MULTIPLE", "UNKNOWN"} else []

        if len(t_partial) > 1:
            ambiguities.append(
                {
                    "token": clean,
                    "reason": f"Multiple teachers match '{clean}': {', '.join(t.name for t in t_partial)}.",
                    "candidates": [{"type": "TEACHER", "id": t.id, "name": t.name} for t in t_partial],
                }
            )
        elif len(r_partial) > 1:
            ambiguities.append(
                {
                    "token": clean,
                    "reason": f"Multiple rooms match '{clean}': {', '.join(r.name for r in r_partial)}.",
                    "candidates": [{"type": "ROOM", "id": r.id, "name": r.name} for r in r_partial],
                }
            )
        elif len(t_partial) == 1 and not r_partial:
            resolved_teachers.append(t_partial[0])
        elif len(r_partial) == 1 and not t_partial:
            resolved_rooms.append(r_partial[0])
        elif len(t_partial) == 1 and len(r_partial) == 1:
            ambiguities.append(
                {
                    "token": clean,
                    "reason": f"'{clean}' matches both teacher '{t_partial[0].name}' and room '{r_partial[0].name}'.",
                    "candidates": [
                        {"type": "TEACHER", "id": t_partial[0].id, "name": t_partial[0].name},
                        {"type": "ROOM", "id": r_partial[0].id, "name": r_partial[0].name},
                    ],
                }
            )
        else:
            unknown_names.append(clean)

    # Deduplicate while preserving order
    seen_t = set()
    unique_teachers = []
    for t in resolved_teachers:
        if t.id not in seen_t:
            seen_t.add(t.id)
            unique_teachers.append(t)

    seen_r = set()
    unique_rooms = []
    for r in resolved_rooms:
        if r.id not in seen_r:
            seen_r.add(r.id)
            unique_rooms.append(r)

    return {
        "teachers": unique_teachers,
        "rooms": unique_rooms,
        "unknown_names": unknown_names,
        "ambiguities": ambiguities,
        "has_ambiguity": len(ambiguities) > 0,
        "has_unknown": len(unknown_names) > 0,
    }
