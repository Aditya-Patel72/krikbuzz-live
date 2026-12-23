"""Match model."""
from datetime import datetime, timezone
from backend.extensions import db


class Match(db.Model):
    __tablename__ = "matches"

    id = db.Column(db.String(64), primary_key=True)  # e.g. "demo"
    name = db.Column(db.String(200), nullable=False)
    venue = db.Column(db.String(200), nullable=True)
    format = db.Column(db.String(20), nullable=False, default="T20")
    total_overs = db.Column(db.Integer, nullable=False, default=20)
    status = db.Column(db.String(30), nullable=False, default="live", index=True)  # upcoming, live, completed
    current_innings = db.Column(db.Integer, nullable=False, default=1)
    team_a_id = db.Column(db.Integer, db.ForeignKey("teams.id"), nullable=True)
    team_b_id = db.Column(db.Integer, db.ForeignKey("teams.id"), nullable=True)
    winner_team_id = db.Column(db.Integer, db.ForeignKey("teams.id"), nullable=True)
    result_text = db.Column(db.String(255), nullable=True)
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    team_a = db.relationship("Team", foreign_keys=[team_a_id])
    team_b = db.relationship("Team", foreign_keys=[team_b_id])
    winner_team = db.relationship("Team", foreign_keys=[winner_team_id])
    innings = db.relationship(
        "Innings",
        back_populates="match",
        order_by="Innings.innings_number",
        cascade="all, delete-orphan",
    )
    simulator_state = db.relationship(
        "SimulatorState",
        back_populates="match",
        uselist=False,
        cascade="all, delete-orphan",
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "venue": self.venue,
            "format": self.format,
            "total_overs": self.total_overs,
            "status": self.status,
            "current_innings": self.current_innings,
            "team_a": self.team_a.to_dict() if self.team_a else None,
            "team_b": self.team_b.to_dict() if self.team_b else None,
            "winner": self.winner_team.to_dict() if self.winner_team else None,
            "result_text": self.result_text,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
