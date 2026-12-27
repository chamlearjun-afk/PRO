from models.database import db
from models.teacher import utcnow


class Room(db.Model):
    __tablename__ = "rooms"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), nullable=False, unique=True, index=True)
    room_type = db.Column(db.String(20), nullable=False, default="CLASSROOM")  # CLASSROOM or LAB
    lab_type = db.Column(db.String(80), nullable=True)
    capacity = db.Column(db.Integer, nullable=True)  # Nullable: unconfigured capacity is unknown
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    availabilities = db.relationship(
        "RoomAvailability",
        back_populates="room",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        db.CheckConstraint("room_type IN ('CLASSROOM', 'LAB')", name="ck_room_type"),
        db.CheckConstraint("capacity IS NULL OR capacity > 0", name="ck_room_capacity_pos"),
    )

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "room_type": self.room_type,
            "lab_type": self.lab_type,
            "capacity": self.capacity,
            "is_active": self.is_active,
        }
