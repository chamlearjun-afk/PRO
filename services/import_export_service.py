import csv
import io
from models import (
    db,
    AuditLog,
    ClassGroup,
    Disruption,
    Room,
    Subject,
    Teacher,
    TimetableEntry,
    TimetableVersion,
)
from services.time_utils import intervals_overlap, parse_time_str
from services.version_service import get_active_version


REQUIRED_TIMETABLE_COLUMNS = {"class", "subject", "teacher", "room", "start_time", "end_time"}


def preview_timetable_csv(csv_text: str) -> dict:
    """
    Validate CSV columns, data types, entity references, time intervals,
    duplicates, and intra-file conflicts before allowing import confirmation.
    """
    reader = csv.DictReader(io.StringIO(csv_text.strip()))
    if not reader.fieldnames:
        return {"ok": False, "error": "CSV file is empty or missing header row.", "rows": [], "errors": []}

    normalized_headers = {h.strip().lower() for h in reader.fieldnames if h}
    missing_cols = REQUIRED_TIMETABLE_COLUMNS - normalized_headers
    if missing_cols:
        return {
            "ok": False,
            "error": f"Missing required CSV column(s): {', '.join(sorted(missing_cols))}.",
            "rows": [],
            "errors": [],
        }

    teachers_by_name = {t.name.lower(): t for t in Teacher.query.all()}
    rooms_by_name = {r.name.lower(): r for r in Room.query.all()}
    subjects_by_name = {s.name.lower(): s for s in Subject.query.all()}
    classes_by_name = {c.name.lower(): c for c in ClassGroup.query.all()}

    valid_rows = []
    row_errors = []
    seen_keys = set()

    for idx, raw_row in enumerate(reader, start=2):
        row = {k.strip().lower(): (v or "").strip() for k, v in raw_row.items() if k}
        errs = []

        c_obj = classes_by_name.get(row.get("class", "").lower())
        s_obj = subjects_by_name.get(row.get("subject", "").lower())
        t_obj = teachers_by_name.get(row.get("teacher", "").lower())
        r_obj = rooms_by_name.get(row.get("room", "").lower())

        if not c_obj:
            errs.append(f"Unknown class '{row.get('class')}'.")
        if not s_obj:
            errs.append(f"Unknown subject '{row.get('subject')}'.")
        if not t_obj:
            errs.append(f"Unknown teacher '{row.get('teacher')}'.")
        if not r_obj:
            errs.append(f"Unknown room '{row.get('room')}'.")

        st = parse_time_str(row.get("start_time"))
        et = parse_time_str(row.get("end_time"))
        if not st or not et:
            errs.append("Invalid start_time or end_time.")
        elif st >= et:
            errs.append("start_time must be strictly before end_time.")

        session_type = (row.get("session_type") or (s_obj.session_type if s_obj else "LECTURE")).upper()
        if session_type not in {"LECTURE", "LAB"}:
            errs.append(f"Invalid session_type '{session_type}'.")

        if not errs:
            dup_key = (c_obj.id, s_obj.id, t_obj.id, r_obj.id, st.strftime("%H:%M"), et.strftime("%H:%M"))
            if dup_key in seen_keys:
                errs.append("Duplicate timetable row in CSV.")
            seen_keys.add(dup_key)

            # Check conflicts against already parsed valid_rows
            for prev in valid_rows:
                if intervals_overlap(st, et, prev["_st"], prev["_et"]):
                    if prev["teacher_id"] == t_obj.id:
                        errs.append(f"Teacher {t_obj.name} clash with row {prev['row_num']}.")
                    if prev["class_group_id"] == c_obj.id:
                        errs.append(f"Class {c_obj.name} clash with row {prev['row_num']}.")
                    if prev["room_id"] == r_obj.id:
                        errs.append(f"Room {r_obj.name} clash with row {prev['row_num']}.")

        if errs:
            row_errors.append({"row_num": idx, "raw": row, "errors": errs})
        else:
            valid_rows.append({
                "row_num": idx,
                "class_group_id": c_obj.id,
                "class_name": c_obj.name,
                "subject_id": s_obj.id,
                "subject_name": s_obj.name,
                "teacher_id": t_obj.id,
                "teacher_name": t_obj.name,
                "room_id": r_obj.id,
                "room_name": r_obj.name,
                "start_time": st.strftime("%H:%M"),
                "end_time": et.strftime("%H:%M"),
                "session_type": session_type,
                "day_of_week": row.get("day_of_week") or None,
                "_st": st,
                "_et": et,
            })

    clean_rows = [{k: v for k, v in r.items() if not k.startswith("_")} for r in valid_rows]
    return {
        "ok": len(row_errors) == 0 and len(clean_rows) > 0,
        "rows": clean_rows,
        "errors": row_errors,
        "total_rows": len(clean_rows) + len(row_errors),
    }


def confirm_timetable_csv_import(csv_text: str, actor: str = "coordinator") -> dict:
    preview = preview_timetable_csv(csv_text)
    if not preview["ok"]:
        return {"ok": False, "error": "Import blocked due to validation errors.", "preview": preview}

    active = get_active_version()
    next_num = (active.version_number + 1) if active else 1
    if active:
        active.is_active = False

    new_v = TimetableVersion(
        version_number=next_num,
        parent_version_id=active.id if active else None,
        description=f"CSV Timetable Import ({len(preview['rows'])} entries)",
        is_active=True,
        created_by=actor,
    )
    db.session.add(new_v)
    db.session.flush()

    for r in preview["rows"]:
        st = parse_time_str(r["start_time"])
        et = parse_time_str(r["end_time"])
        db.session.add(
            TimetableEntry(
                version_id=new_v.id,
                class_group_id=r["class_group_id"],
                subject_id=r["subject_id"],
                teacher_id=r["teacher_id"],
                room_id=r["room_id"],
                day_of_week=r["day_of_week"],
                start_time=st,
                end_time=et,
                session_type=r["session_type"],
            )
        )

    db.session.add(
        AuditLog(
            event_type="TIMETABLE_CSV_IMPORTED",
            entity_type="TimetableVersion",
            entity_id=new_v.id,
            actor=actor,
            summary=f"Imported {len(preview['rows'])} timetable entries into Version {new_v.version_number}.",
        )
    )
    db.session.commit()
    return {"ok": True, "version": new_v.to_dict(), "imported_count": len(preview["rows"])}


def export_timetable_csv(version_id: int | None = None) -> str:
    if version_id is None:
        active = get_active_version()
        version_id = active.id if active else None

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Version", "Class", "Subject", "SessionType", "Teacher", "Room", "StartTime", "EndTime", "ModifiedByRepair"])
    if version_id is not None:
        entries = (
            TimetableEntry.query.filter_by(version_id=version_id)
            .order_by(TimetableEntry.start_time, TimetableEntry.class_group_id)
            .all()
        )
        for e in entries:
            writer.writerow([
                e.version.version_number,
                e.class_group.name,
                e.subject.name,
                e.session_type,
                e.teacher.name,
                e.room.name,
                e.start_time.strftime("%H:%M"),
                e.end_time.strftime("%H:%M"),
                "Yes" if e.is_modified_by_repair else "No",
            ])
    return output.getvalue()


def export_history_csv() -> str:
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["ID", "CreatedAt", "Request", "SourceMode", "ResourceType", "TargetDate", "StartTime", "EndTime", "Status"])
    for d in Disruption.query.order_by(Disruption.created_at.desc()).all():
        writer.writerow([
            d.id,
            d.created_at.isoformat() if d.created_at else "",
            d.raw_text,
            d.source_mode,
            d.resource_type or "",
            d.target_date.isoformat() if d.target_date else "",
            d.start_time.strftime("%H:%M") if d.start_time else "",
            d.end_time.strftime("%H:%M") if d.end_time else "",
            d.status,
        ])
    return output.getvalue()
