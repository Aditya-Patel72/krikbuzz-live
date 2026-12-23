"""Leaderboard aggregation service (M4)."""
from sqlalchemy import func, case
from backend.extensions import db
from backend.models import Prediction, User


def get_match_leaderboard(match_id: str, limit: int = 50) -> list[dict]:
    """Return ranked leaderboard for a match based on scored predictions."""
    rows = (
        db.session.query(
            User.id.label("user_id"),
            User.name.label("username"),
            func.coalesce(func.sum(Prediction.points), 0).label("points"),
            func.count(Prediction.id).label("total_predictions"),
            func.sum(case((Prediction.points == 10, 1), else_=0)).label("correct_predictions"),
            func.sum(case((Prediction.points == 3, 1), else_=0)).label("adjacent_predictions"),
        )
        .join(Prediction, Prediction.user_id == User.id)
        .filter(Prediction.match_id == match_id, Prediction.points.isnot(None))
        .group_by(User.id, User.name)
        .order_by(
            func.coalesce(func.sum(Prediction.points), 0).desc(),
            func.sum(case((Prediction.points == 10, 1), else_=0)).desc(),
            User.name.asc(),
        )
        .limit(limit)
        .all()
    )

    leaderboard = []
    for rank, row in enumerate(rows, start=1):
        total = int(row.total_predictions or 0)
        correct = int(row.correct_predictions or 0)
        accuracy = round((correct / total) * 100, 1) if total > 0 else 0.0
        leaderboard.append({
            "rank": rank,
            "user_id": row.user_id,
            "username": row.username,
            "points": int(row.points or 0),
            "correct_predictions": correct,
            "adjacent_predictions": int(row.adjacent_predictions or 0),
            "total_predictions": total,
            "accuracy": accuracy,
        })
    return leaderboard
