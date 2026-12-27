from models import TimetableVersion, TimetableEntry


def get_active_version() -> TimetableVersion | None:
    return TimetableVersion.query.filter_by(is_active=True).order_by(TimetableVersion.version_number.desc()).first()


def get_version_entries(version_id: int) -> list[TimetableEntry]:
    return (
        TimetableEntry.query.filter_by(version_id=version_id)
        .order_by(TimetableEntry.start_time, TimetableEntry.class_group_id)
        .all()
    )


def get_all_versions() -> list[TimetableVersion]:
    return TimetableVersion.query.order_by(TimetableVersion.version_number.desc()).all()
