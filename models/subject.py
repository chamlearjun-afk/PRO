from models.database import db
from models.teacher import utcnow


class Subject(db.Model):
    __tablename__ = "subjects"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False, unique=True, index=True)
    code = db.Column(db.String(30), nullable=True)
    session_type = db.Column(db.String(20), nullable=False, default="LECTURE")  # LECTURE or LAB
    requires_lab = db.Column(db.Boolean, nullable=False, default=False)
    required_lab_type = db.Column(db.String(80), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    __table_args__ = (
        db.CheckConstraint("session_type IN ('LECTURE', 'LAB')", name="ck_subject_session_type"),
    )

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "code": self.code,
            "session_type": self.session_type,
            "requires_lab": self.requires_lab,
            "required_lab_type": self.required_lab_type,
        }
