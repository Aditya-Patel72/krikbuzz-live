"""Leaderboard routes (M4)."""
from flask import Blueprint, jsonify
from backend.extensions import db
from backend.models import Match
from backend.services.leaderboard_service import get_match_leaderboard

leaderboard_bp = Blueprint("leaderboard", __name__, url_prefix="/api/matches")


@leaderboard_bp.get("/<string:match_id>/leaderboard")
def get_leaderboard(match_id: str):
    match = db.session.get(Match, match_id)
    if not match:
        return jsonify({"error": f"Match '{match_id}' not found."}), 404
    board = get_match_leaderboard(match_id)
    return jsonify({"matchId": match_id, "leaderboard": board}), 200
