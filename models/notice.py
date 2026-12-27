from models.database import db
from models.teacher import utcnow


class StudentNotice(db.Model):
    __tablename__ = "student_notices"

    id = db.Column(db.Integer, primary_key=True)
    disruption_id = db.Column(db.Integer, db.ForeignKey("disruptions.id"), nullable=False, index=True)
    proposal_id = db.Column(db.Integer, db.ForeignKey("repair_proposals.id"), nullable=False)
    timetable_version_id = db.Column(db.Integer, db.ForeignKey("timetable_versions.id"), nullable=False)
    class_group_id = db.Column(db.Integer, db.ForeignKey("class_groups.id"), nullable=False, index=True)
    target_date = db.Column(db.Date, nullable=True)
    subject_name = db.Column(db.String(120), nullable=False)
    lecture_time = db.Column(db.String(40), nullable=False)
    previous_teacher = db.Column(db.String(120), nullable=False)
    new_teacher = db.Column(db.String(120), nullable=False)
    previous_room = db.Column(db.String(80), nullable=False)
    new_room = db.Column(db.String(80), nullable=False)
    message = db.Column(db.Text, nullable=False)
    approval_status = db.Column(db.String(30), nullable=False, default="APPROVED")
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    class_group = db.relationship("ClassGroup")
    version = db.relationship("TimetableVersion")

    def to_dict(self):
        return {
            "id": self.id,
            "disruption_id": self.disruption_id,
            "proposal_id": self.proposal_id,
            "timetable_version_id": self.timetable_version_id,
            "version_number": self.version.version_number if self.version else None,
            "class_group_id": self.class_group_id,
            "class_name": self.class_group.name if self.class_group else None,
            "target_date": self.target_date.isoformat() if self.target_date else None,
            "subject_name": self.subject_name,
            "lecture_time": self.lecture_time,
            "previous_teacher": self.previous_teacher,
            "new_teacher": self.new_teacher,
            "previous_room": self.previous_room,
            "new_room": self.new_room,
            "message": self.message,
            "approval_status": self.approval_status,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
