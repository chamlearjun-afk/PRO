from models import db, StudentNotice, Disruption, RepairProposal, TimetableVersion


def generate_notices_for_approval(
    disruption: Disruption,
    proposal: RepairProposal,
    new_version: TimetableVersion,
) -> list[StudentNotice]:
    """
    Generate short, class-specific student notices strictly AFTER coordinator approval.
    """
    notices = []
    date_label = disruption.target_date.strftime("%d %b %Y") if disruption.target_date else "Scheduled Date"

    for ch in proposal.changes:
        t_changed = ch["new_teacher_id"] != ch["old_teacher_id"]
        r_changed = ch["new_room_id"] != ch["old_room_id"]
        if not t_changed and not r_changed:
            continue

        time_label = f"{ch['start_time']}–{ch['end_time']}"
        updates = []
        if t_changed:
            updates.append(f"Teacher changed from {ch['old_teacher_name']} to {ch['new_teacher_name']}")
        if r_changed:
            updates.append(f"Room changed from {ch['old_room_name']} to {ch['new_room_name']}")

        msg = (
            f"Timetable Update ({date_label}) for {ch['class_name']}: "
            f"{ch['subject_name']} ({time_label}) — {'; '.join(updates)}. "
            f"[Timetable v{new_version.version_number}]"
        )

        notice = StudentNotice(
            disruption_id=disruption.id,
            proposal_id=proposal.id,
            timetable_version_id=new_version.id,
            class_group_id=ch["class_group_id"],
            target_date=disruption.target_date,
            subject_name=ch["subject_name"],
            lecture_time=time_label,
            previous_teacher=ch["old_teacher_name"],
            new_teacher=ch["new_teacher_name"],
            previous_room=ch["old_room_name"],
            new_room=ch["new_room_name"],
            message=msg,
            approval_status="APPROVED",
        )
        db.session.add(notice)
        notices.append(notice)

    return notices
