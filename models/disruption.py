from models.database import db
from models.teacher import utcnow


class Disruption(db.Model):
    __tablename__ = "disruptions"

    id = db.Column(db.Integer, primary_key=True)
    raw_text = db.Column(db.Text, nullable=False)
    source_mode = db.Column(db.String(40), nullable=False, default="DETERMINISTIC_FALLBACK")
    ai_confidence = db.Column(db.Float, nullable=True)
    parsed_payload = db.Column(db.JSON, nullable=True)
    resource_type = db.Column(db.String(30), nullable=True)  # TEACHER, ROOM, LAB, MULTIPLE
    resource_ids = db.Column(db.JSON, nullable=True)  # List of resolved IDs
    disruption_category = db.Column(db.String(60), nullable=True)
    target_date = db.Column(db.Date, nullable=True)
    day_of_week = db.Column(db.String(10), nullable=True)
    start_time = db.Column(db.Time, nullable=True)
    end_time = db.Column(db.Time, nullable=True)
    is_full_day = db.Column(db.Boolean, nullable=False, default=False)
    status = db.Column(db.String(40), nullable=False, default="RECEIVED", index=True)
    clarification_prompt = db.Column(db.Text, nullable=True)
    base_version_id = db.Column(db.Integer, db.ForeignKey("timetable_versions.id"), nullable=True)
    readiness_report = db.Column(db.JSON, nullable=True)
    impact_report = db.Column(db.JSON, nullable=True)
    created_by = db.Column(db.String(100), nullable=False, default="coordinator")
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)

    proposals = db.relationship(
        "RepairProposal",
        back_populates="disruption",
        cascade="all, delete-orphan",
        order_by="RepairProposal.option_rank",
    )
    base_version = db.relationship("TimetableVersion")

    def to_dict(self):
        return {
            "id": self.id,
            "raw_text": self.raw_text,
            "source_mode": self.source_mode,
            "ai_confidence": self.ai_confidence,
            "parsed_payload": self.parsed_payload,
            "resource_type": self.resource_type,
            "resource_ids": self.resource_ids,
            "disruption_category": self.disruption_category,
            "target_date": self.target_date.isoformat() if self.target_date else None,
            "day_of_week": self.day_of_week,
            "start_time": self.start_time.strftime("%H:%M") if self.start_time else None,
            "end_time": self.end_time.strftime("%H:%M") if self.end_time else None,
            "is_full_day": self.is_full_day,
            "status": self.status,
            "clarification_prompt": self.clarification_prompt,
            "base_version_id": self.base_version_id,
            "readiness_report": self.readiness_report,
            "impact_report": self.impact_report,
            "created_by": self.created_by,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
