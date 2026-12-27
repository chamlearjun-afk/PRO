from models.database import db
from models.teacher import utcnow


class ClassGroup(db.Model):
    __tablename__ = "class_groups"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), nullable=False, unique=True, index=True)
    student_count = db.Column(db.Integer, nullable=True)  # Nullable: unconfigured capacity is unknown, not 0
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    __table_args__ = (
        db.CheckConstraint("student_count IS NULL OR student_count > 0", name="ck_class_student_count_pos"),
    )

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "student_count": self.student_count,
        }
