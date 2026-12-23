"""Team model."""
from backend.extensions import db


class Team(db.Model):
    __tablename__ = "teams"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False, unique=True)
    short_name = db.Column(db.String(10), nullable=False, unique=True)
    logo = db.Column(db.String(255), nullable=True)

    players = db.relationship("Player", back_populates="team", lazy="dynamic")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "short_name": self.short_name,
            "logo": self.logo,
        }
