from datetime import datetime, timezone
from models.database import db


def utcnow():
    return datetime.now(timezone.utc)


class Teacher(db.Model):
    __tablename__ = "teachers"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False, unique=True, index=True)
    short_code = db.Column(db.String(20), nullable=True)
    email = db.Column(db.String(200), nullable=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    qualifications = db.relationship(
        "TeacherSubjectQualification",
        back_populates="teacher",
        cascade="all, delete-orphan",
    )
    availabilities = db.relationship(
        "TeacherAvailability",
        back_populates="teacher",
        cascade="all, delete-orphan",
    )

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "short_code": self.short_code,
            "email": self.email,
            "is_active": self.is_active,
        }
