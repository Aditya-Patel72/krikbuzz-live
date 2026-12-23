"""Ball-by-ball delivery model with unique increasing sequence per match."""
from datetime import datetime, timezone
from backend.extensions import db


class Ball(db.Model):
    __tablename__ = "balls"
    __table_args__ = (
        db.UniqueConstraint("match_id", "seq", name="uq_balls_match_seq"),
        db.Index("ix_balls_match_innings_over", "match_id", "innings_id", "over_number"),
    )

    id = db.Column(db.Integer, primary_key=True)
    match_id = db.Column(db.String(64), db.ForeignKey("matches.id", ondelete="CASCADE"), nullable=False, index=True)
    innings_id = db.Column(db.Integer, db.ForeignKey("innings.id", ondelete="CASCADE"), nullable=False, index=True)
    seq = db.Column(db.Integer, nullable=False, index=True)
    over_number = db.Column(db.Integer, nullable=False)  # 0-indexed completed over number (0 = 1st over)
    ball_number = db.Column(db.Integer, nullable=False)  # 1..6 legal ball within over (0 for wide/nb before 1st legal)
    striker_id = db.Column(db.Integer, db.ForeignKey("players.id"), nullable=False)
    non_striker_id = db.Column(db.Integer, db.ForeignKey("players.id"), nullable=True)
    bowler_id = db.Column(db.Integer, db.ForeignKey("players.id"), nullable=False)
    batter_runs = db.Column(db.Integer, nullable=False, default=0)
    extra_runs = db.Column(db.Integer, nullable=False, default=0)
    extras_type = db.Column(db.String(20), nullable=True)  # wide, noball, bye, legbye, None
    total_runs = db.Column(db.Integer, nullable=False, default=0)
    is_legal = db.Column(db.Boolean, nullable=False, default=True)
    is_wicket = db.Column(db.Boolean, nullable=False, default=False)
    wicket_type = db.Column(db.String(30), nullable=True)  # bowled, caught, runout, lbw, stumped
    commentary = db.Column(db.Text, nullable=True)
    score_after = db.Column(db.Integer, nullable=False, default=0)
    wickets_after = db.Column(db.Integer, nullable=False, default=0)
    overs_after = db.Column(db.String(10), nullable=False, default="0.0")
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    innings = db.relationship("Innings", back_populates="balls")
    striker = db.relationship("Player", foreign_keys=[striker_id])
    non_striker = db.relationship("Player", foreign_keys=[non_striker_id])
    bowler = db.relationship("Player", foreign_keys=[bowler_id])

    def to_event_dict(self) -> dict:
        """Canonical payload matching the API & WebSocket contract."""
        return {
            "type": "ball",
            "seq": self.seq,
            "matchId": self.match_id,
            "innings": self.innings.innings_number if self.innings else 1,
            "over": self.over_number,
            "ball": self.ball_number,
            "runs": self.total_runs,
            "batterRuns": self.batter_runs,
            "extraRuns": self.extra_runs,
            "extrasType": self.extras_type,
            "isLegal": self.is_legal,
            "isWicket": self.is_wicket,
            "wicketType": self.wicket_type,
            "totalScore": self.score_after,
            "wickets": self.wickets_after,
            "overs": self.overs_after,
            "striker": self.striker.name if self.striker else "Batter",
            "bowler": self.bowler.name if self.bowler else "Bowler",
            "commentary": self.commentary,
            "timestamp": self.created_at.isoformat() if self.created_at else None,
        }
