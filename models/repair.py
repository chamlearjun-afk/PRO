from models.database import db
from models.teacher import utcnow


class RepairProposal(db.Model):
    __tablename__ = "repair_proposals"

    id = db.Column(db.Integer, primary_key=True)
    disruption_id = db.Column(db.Integer, db.ForeignKey("disruptions.id", ondelete="CASCADE"), nullable=False, index=True)
    base_version_id = db.Column(db.Integer, db.ForeignKey("timetable_versions.id"), nullable=False)
    option_rank = db.Column(db.Integer, nullable=False, default=1)
    changes = db.Column(db.JSON, nullable=False)
    score_tuple = db.Column(db.JSON, nullable=True)
    explanation = db.Column(db.Text, nullable=False)
    validation_status = db.Column(db.String(30), nullable=False, default="FAIL")  # PASS, FAIL, NOT CONFIGURED
    validation_report = db.Column(db.JSON, nullable=True)
    status = db.Column(db.String(30), nullable=False, default="PROPOSED", index=True)  # PROPOSED, APPROVED, REJECTED, STALE
    approved_by = db.Column(db.String(100), nullable=True)
    approved_at = db.Column(db.DateTime(timezone=True), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    disruption = db.relationship("Disruption", back_populates="proposals")
    base_version = db.relationship("TimetableVersion")

    def to_dict(self):
        return {
            "id": self.id,
            "disruption_id": self.disruption_id,
            "base_version_id": self.base_version_id,
            "option_rank": self.option_rank,
            "changes": self.changes,
            "score_tuple": self.score_tuple,
            "explanation": self.explanation,
            "validation_status": self.validation_status,
            "validation_report": self.validation_report,
            "status": self.status,
            "approved_by": self.approved_by,
            "approved_at": self.approved_at.isoformat() if self.approved_at else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
