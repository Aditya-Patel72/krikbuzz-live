"""Innings model."""
from backend.extensions import db


class Innings(db.Model):
    __tablename__ = "innings"
    __table_args__ = (
        db.UniqueConstraint("match_id", "innings_number", name="uq_innings_match_number"),
    )

    id = db.Column(db.Integer, primary_key=True)
    match_id = db.Column(db.String(64), db.ForeignKey("matches.id", ondelete="CASCADE"), nullable=False, index=True)
    innings_number = db.Column(db.Integer, nullable=False)
    batting_team_id = db.Column(db.Integer, db.ForeignKey("teams.id"), nullable=False)
    bowling_team_id = db.Column(db.Integer, db.ForeignKey("teams.id"), nullable=False)
    total_runs = db.Column(db.Integer, nullable=False, default=0)
    wickets = db.Column(db.Integer, nullable=False, default=0)
    legal_balls = db.Column(db.Integer, nullable=False, default=0)
    target = db.Column(db.Integer, nullable=True)
    status = db.Column(db.String(20), nullable=False, default="in_progress")  # in_progress, completed
    striker_id = db.Column(db.Integer, db.ForeignKey("players.id"), nullable=True)
    non_striker_id = db.Column(db.Integer, db.ForeignKey("players.id"), nullable=True)
    bowler_id = db.Column(db.Integer, db.ForeignKey("players.id"), nullable=True)
    next_batter_index = db.Column(db.Integer, nullable=False, default=2)
    summary_text = db.Column(db.Text, nullable=True)
    summary_highlights = db.Column(db.JSON, nullable=True)

    match = db.relationship("Match", back_populates="innings")
    batting_team = db.relationship("Team", foreign_keys=[batting_team_id])
    bowling_team = db.relationship("Team", foreign_keys=[bowling_team_id])
    striker = db.relationship("Player", foreign_keys=[striker_id])
    non_striker = db.relationship("Player", foreign_keys=[non_striker_id])
    bowler = db.relationship("Player", foreign_keys=[bowler_id])
    balls = db.relationship(
        "Ball",
        back_populates="innings",
        order_by="Ball.seq",
        cascade="all, delete-orphan",
    )

    @property
    def overs_display(self) -> str:
        return f"{self.legal_balls // 6}.{self.legal_balls % 6}"

    @property
    def run_rate(self) -> float:
        if self.legal_balls <= 0:
            return 0.0
        return round((self.total_runs * 6) / self.legal_balls, 2)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "match_id": self.match_id,
            "innings_number": self.innings_number,
            "batting_team": self.batting_team.to_dict() if self.batting_team else None,
            "bowling_team": self.bowling_team.to_dict() if self.bowling_team else None,
            "total_runs": self.total_runs,
            "wickets": self.wickets,
            "legal_balls": self.legal_balls,
            "overs": self.overs_display,
            "run_rate": self.run_rate,
            "target": self.target,
            "status": self.status,
            "striker": self.striker.to_dict() if self.striker else None,
            "non_striker": self.non_striker.to_dict() if self.non_striker else None,
            "bowler": self.bowler.to_dict() if self.bowler else None,
            "summary_text": self.summary_text,
            "summary_highlights": self.summary_highlights or [],
        }
