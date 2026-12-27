from models.database import db
from models.teacher import utcnow


class TimetableVersion(db.Model):
    __tablename__ = "timetable_versions"

    id = db.Column(db.Integer, primary_key=True)
    version_number = db.Column(db.Integer, nullable=False, unique=True, index=True)
    parent_version_id = db.Column(db.Integer, db.ForeignKey("timetable_versions.id"), nullable=True)
    disruption_id = db.Column(db.Integer, nullable=True)
    description = db.Column(db.String(255), nullable=False)
    is_active = db.Column(db.Boolean, nullable=False, default=False, index=True)
    created_by = db.Column(db.String(100), nullable=False, default="system")
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    entries = db.relationship(
        "TimetableEntry",
        back_populates="version",
        cascade="all, delete-orphan",
    )

    def to_dict(self):
        return {
            "id": self.id,
            "version_number": self.version_number,
            "parent_version_id": self.parent_version_id,
            "disruption_id": self.disruption_id,
            "description": self.description,
            "is_active": self.is_active,
            "created_by": self.created_by,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
