"""MatchEvent and SimulatorState models."""
from datetime import datetime, timezone
from backend.extensions import db


class MatchEvent(db.Model):
    __tablename__ = "match_events"
    __table_args__ = (
        db.UniqueConstraint("match_id", "seq", name="uq_match_events_match_seq"),
    )

    id = db.Column(db.Integer, primary_key=True)
    match_id = db.Column(db.String(64), db.ForeignKey("matches.id", ondelete="CASCADE"), nullable=False, index=True)
    seq = db.Column(db.Integer, nullable=False, index=True)
    event_type = db.Column(db.String(40), nullable=False)  # ball, commentary, over_end, innings_end, match_end
    payload = db.Column(db.JSON, nullable=False)
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "match_id": self.match_id,
            "seq": self.seq,
            "event_type": self.event_type,
            "payload": self.payload,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class SimulatorState(db.Model):
    __tablename__ = "simulator_states"

    id = db.Column(db.Integer, primary_key=True)
    match_id = db.Column(db.String(64), db.ForeignKey("matches.id", ondelete="CASCADE"), unique=True, nullable=False, index=True)
    is_running = db.Column(db.Boolean, nullable=False, default=False)
    current_seq = db.Column(db.Integer, nullable=False, default=0)
    owner_id = db.Column(db.String(120), nullable=True)
    lock_expires_at = db.Column(db.DateTime(timezone=True), nullable=True)
    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    match = db.relationship("Match", back_populates="simulator_state")

    def to_dict(self) -> dict:
        return {
            "match_id": self.match_id,
            "is_running": self.is_running,
            "current_seq": self.current_seq,
            "owner_id": self.owner_id,
            "lock_expires_at": self.lock_expires_at.isoformat() if self.lock_expires_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
