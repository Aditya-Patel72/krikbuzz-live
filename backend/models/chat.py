"""ChatMessage model."""
from datetime import datetime, timezone
from backend.extensions import db


class ChatMessage(db.Model):
    __tablename__ = "chat_messages"
    __table_args__ = (
        db.Index("ix_chat_match_created", "match_id", "created_at"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    match_id = db.Column(db.String(64), db.ForeignKey("matches.id", ondelete="CASCADE"), nullable=False, index=True)
    text = db.Column(db.String(500), nullable=False)
    moderation_status = db.Column(db.String(20), nullable=False, default="approved")  # approved, rejected
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    user = db.relationship("User", back_populates="chat_messages")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "user_id": self.user_id,
            "username": self.user.name if self.user else "Fan",
            "match_id": self.match_id,
            "text": self.text,
            "moderation_status": self.moderation_status,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
