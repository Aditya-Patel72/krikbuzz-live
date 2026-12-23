"""Ask the Match AI & Commentary routes (M6)."""
from flask import Blueprint, request, jsonify
from backend.extensions import db
from backend.models import Match, Innings
from backend.services.match_qa_service import answer_match_question
from backend.services.commentary_service import generate_innings_summary

ai_bp = Blueprint("ai", __name__, url_prefix="/api/matches")


@ai_bp.post("/<string:match_id>/ask")
def ask_the_match(match_id: str):
    data = request.get_json(silent=True) or {}
    question = (data.get("question") or "").strip()
    result = answer_match_question(match_id, question)
    status = 404 if result.get("source") == "not_found" else (400 if result.get("source") == "validation" else 200)
    return jsonify(result), status


@ai_bp.get("/<string:match_id>/summary")
def get_match_summary(match_id: str):
    match = db.session.get(Match, match_id)
    if not match:
        return jsonify({"error": f"Match '{match_id}' not found."}), 404
    innings_list = Innings.query.filter_by(match_id=match_id).order_by(Innings.innings_number.asc()).all()
    summaries = []
    for inn in innings_list:
        if inn.summary_text:
            summaries.append({
                "innings": inn.innings_number,
                "summary": inn.summary_text,
                "highlights": inn.summary_highlights or [],
            })
        elif inn.status == "completed":
            generated = generate_innings_summary(match_id, inn.innings_number)
            if generated:
                summaries.append(generated)
    return jsonify({"matchId": match_id, "summaries": summaries}), 200
