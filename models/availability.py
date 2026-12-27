from models.database import db
from models.teacher import utcnow


class TeacherAvailability(db.Model):
    __tablename__ = "teacher_availabilities"

    id = db.Column(db.Integer, primary_key=True)
    teacher_id = db.Column(db.Integer, db.ForeignKey("teachers.id", ondelete="CASCADE"), nullable=False, index=True)
    day_of_week = db.Column(db.String(10), nullable=True)  # MON..SUN or None for any/all configured days
    specific_date = db.Column(db.Date, nullable=True, index=True)
    start_time = db.Column(db.Time, nullable=False)
    end_time = db.Column(db.Time, nullable=False)
    status = db.Column(db.String(20), nullable=False, default="AVAILABLE")  # AVAILABLE or BLOCKED
    reason = db.Column(db.String(255), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    teacher = db.relationship("Teacher", back_populates="availabilities")

    __table_args__ = (
        db.CheckConstraint("start_time < end_time", name="ck_teacher_avail_time"),
        db.CheckConstraint("status IN ('AVAILABLE', 'BLOCKED')", name="ck_teacher_avail_status"),
    )

    def to_dict(self):
        return {
            "id": self.id,
            "teacher_id": self.teacher_id,
            "teacher_name": self.teacher.name if self.teacher else None,
            "day_of_week": self.day_of_week,
            "specific_date": self.specific_date.isoformat() if self.specific_date else None,
            "start_time": self.start_time.strftime("%H:%M"),
            "end_time": self.end_time.strftime("%H:%M"),
            "status": self.status,
            "reason": self.reason,
        }


class RoomAvailability(db.Model):
    __tablename__ = "room_availabilities"

    id = db.Column(db.Integer, primary_key=True)
    room_id = db.Column(db.Integer, db.ForeignKey("rooms.id", ondelete="CASCADE"), nullable=False, index=True)
    day_of_week = db.Column(db.String(10), nullable=True)
    specific_date = db.Column(db.Date, nullable=True, index=True)
    start_time = db.Column(db.Time, nullable=False)
    end_time = db.Column(db.Time, nullable=False)
    status = db.Column(db.String(20), nullable=False, default="AVAILABLE")  # AVAILABLE or BLOCKED
    reason = db.Column(db.String(255), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    room = db.relationship("Room", back_populates="availabilities")

    __table_args__ = (
        db.CheckConstraint("start_time < end_time", name="ck_room_avail_time"),
        db.CheckConstraint("status IN ('AVAILABLE', 'BLOCKED')", name="ck_room_avail_status"),
    )

    def to_dict(self):
        return {
            "id": self.id,
            "room_id": self.room_id,
            "room_name": self.room.name if self.room else None,
            "day_of_week": self.day_of_week,
            "specific_date": self.specific_date.isoformat() if self.specific_date else None,
            "start_time": self.start_time.strftime("%H:%M"),
            "end_time": self.end_time.strftime("%H:%M"),
            "status": self.status,
            "reason": self.reason,
        }
