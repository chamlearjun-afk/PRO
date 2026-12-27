from models.database import db
from models.teacher import utcnow


class TeacherSubjectQualification(db.Model):
    __tablename__ = "teacher_subject_qualifications"

    id = db.Column(db.Integer, primary_key=True)
    teacher_id = db.Column(db.Integer, db.ForeignKey("teachers.id", ondelete="CASCADE"), nullable=False, index=True)
    subject_id = db.Column(db.Integer, db.ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False, index=True)
    is_qualified = db.Column(db.Boolean, nullable=False, default=True)
    notes = db.Column(db.String(255), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    teacher = db.relationship("Teacher", back_populates="qualifications")
    subject = db.relationship("Subject")

    __table_args__ = (
        db.UniqueConstraint("teacher_id", "subject_id", name="uq_teacher_subject_qualification"),
    )

    def to_dict(self):
        return {
            "id": self.id,
            "teacher_id": self.teacher_id,
            "teacher_name": self.teacher.name if self.teacher else None,
            "subject_id": self.subject_id,
            "subject_name": self.subject.name if self.subject else None,
            "is_qualified": self.is_qualified,
            "notes": self.notes,
        }
