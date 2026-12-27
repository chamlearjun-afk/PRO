from models.database import db
from models.teacher import utcnow


class TimetableEntry(db.Model):
    __tablename__ = "timetable_entries"

    id = db.Column(db.Integer, primary_key=True)
    version_id = db.Column(db.Integer, db.ForeignKey("timetable_versions.id", ondelete="CASCADE"), nullable=False, index=True)
    class_group_id = db.Column(db.Integer, db.ForeignKey("class_groups.id"), nullable=False, index=True)
    subject_id = db.Column(db.Integer, db.ForeignKey("subjects.id"), nullable=False, index=True)
    teacher_id = db.Column(db.Integer, db.ForeignKey("teachers.id"), nullable=False, index=True)
    room_id = db.Column(db.Integer, db.ForeignKey("rooms.id"), nullable=False, index=True)
    day_of_week = db.Column(db.String(10), nullable=True)  # e.g. MON, TUE, or None if applies to active schedule
    specific_date = db.Column(db.Date, nullable=True, index=True)
    start_time = db.Column(db.Time, nullable=False)
    end_time = db.Column(db.Time, nullable=False)
    session_type = db.Column(db.String(20), nullable=False, default="LECTURE")
    is_modified_by_repair = db.Column(db.Boolean, nullable=False, default=False)
    source_entry_id = db.Column(db.Integer, nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    version = db.relationship("TimetableVersion", back_populates="entries")
    class_group = db.relationship("ClassGroup")
    subject = db.relationship("Subject")
    teacher = db.relationship("Teacher")
    room = db.relationship("Room")

    __table_args__ = (
        db.CheckConstraint("start_time < end_time", name="ck_timetable_entry_time"),
        db.CheckConstraint("session_type IN ('LECTURE', 'LAB')", name="ck_timetable_entry_session_type"),
    )

    def to_dict(self):
        return {
            "id": self.id,
            "version_id": self.version_id,
            "class_group_id": self.class_group_id,
            "class_name": self.class_group.name if self.class_group else None,
            "subject_id": self.subject_id,
            "subject_name": self.subject.name if self.subject else None,
            "teacher_id": self.teacher_id,
            "teacher_name": self.teacher.name if self.teacher else None,
            "room_id": self.room_id,
            "room_name": self.room.name if self.room else None,
            "room_type": self.room.room_type if self.room else None,
            "day_of_week": self.day_of_week,
            "specific_date": self.specific_date.isoformat() if self.specific_date else None,
            "start_time": self.start_time.strftime("%H:%M"),
            "end_time": self.end_time.strftime("%H:%M"),
            "session_type": self.session_type,
            "is_modified_by_repair": self.is_modified_by_repair,
            "source_entry_id": self.source_entry_id,
        }
