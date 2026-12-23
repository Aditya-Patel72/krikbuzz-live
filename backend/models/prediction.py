"""Prediction model with unique constraint per user, match, innings, and over."""
from datetime import datetime, timezone
from backend.extensions import db


class Prediction(db.Model):
    __tablename__ = "predictions"
    __table_args__ = (
        db.UniqueConstraint(
            "user_id",
            "match_id",
            "innings_number",
            "over_number",
            name="uq_prediction_user_match_innings_over",
        ),
        db.Index("ix_predictions_match_innings_over", "match_id", "innings_number", "over_number"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    match_id = db.Column(db.String(64), db.ForeignKey("matches.id", ondelete="CASCADE"), nullable=False, index=True)
    innings_number = db.Column(db.Integer, nullable=False)
    over_number = db.Column(db.Integer, nullable=False)  # 0-indexed over being predicted (or user-provided over int)
    bucket = db.Column(db.String(10), nullable=False)  # "0-5", "6-10", "11+"
    actual_runs = db.Column(db.Integer, nullable=True)
    actual_bucket = db.Column(db.String(10), nullable=True)
    points = db.Column(db.Integer, nullable=True)  # NULL until scored; 10 exact, 3 adjacent, 0 miss
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    user = db.relationship("User", back_populates="predictions")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "user_id": self.user_id,
            "match_id": self.match_id,
            "innings": self.innings_number,
            "over": self.over_number,
            "bucket": self.bucket,
            "actual_runs": self.actual_runs,
            "actual_bucket": self.actual_bucket,
            "points": self.points,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
