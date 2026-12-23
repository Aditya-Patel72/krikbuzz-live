"""Match, scoreboard, and ball replay routes."""
from flask import Blueprint, request, jsonify
from backend.extensions import db
from backend.models import Match, Innings, Ball, SimulatorState
from backend.services.cricket_engine import calculate_required_run_rate

match_bp = Blueprint("matches", __name__, url_prefix="/api")


def _serialize_match_detail(match: Match) -> dict:
    data = match.to_dict()
    innings_list = [inn.to_dict() for inn in match.innings]
    current_inn = next(
        (inn for inn in match.innings if inn.innings_number == match.current_innings),
        match.innings[-1] if match.innings else None,
    )

    data["innings"] = innings_list
    if current_inn:
        runs_req = None
        rrr = None
        balls_left = max(0, match.total_overs * 6 - current_inn.legal_balls)
        if current_inn.target is not None:
            runs_req = max(0, current_inn.target - current_inn.total_runs)
            rrr = calculate_required_run_rate(runs_req, balls_left)

        recent_balls = (
            Ball.query.filter_by(match_id=match.id, innings_id=current_inn.id)
            .order_by(Ball.seq.desc())
            .limit(12)
            .all()
        )
        data["scoreboard"] = {
            "innings": current_inn.innings_number,
            "batting_team": current_inn.batting_team.to_dict() if current_inn.batting_team else None,
            "bowling_team": current_inn.bowling_team.to_dict() if current_inn.bowling_team else None,
            "total_runs": current_inn.total_runs,
            "wickets": current_inn.wickets,
            "legal_balls": current_inn.legal_balls,
            "overs": current_inn.overs_display,
            "run_rate": current_inn.run_rate,
            "target": current_inn.target,
            "runs_required": runs_req,
            "required_run_rate": rrr,
            "balls_remaining": balls_left,
            "striker": current_inn.striker.to_dict() if current_inn.striker else None,
            "non_striker": current_inn.non_striker.to_dict() if current_inn.non_striker else None,
            "bowler": current_inn.bowler.to_dict() if current_inn.bowler else None,
            "recent_balls": [b.to_event_dict() for b in reversed(recent_balls)],
        }
    sim = SimulatorState.query.filter_by(match_id=match.id).first()
    data["simulator"] = sim.to_dict() if sim else None
    return data


@match_bp.get("/health")
def health():
    return jsonify({"status": "ok"}), 200


@match_bp.get("/matches")
def list_matches():
    matches = Match.query.order_by(Match.created_at.desc()).all()
    return jsonify({"matches": [_serialize_match_detail(m) for m in matches]}), 200


@match_bp.get("/matches/<string:match_id>")
def get_match(match_id: str):
    match = db.session.get(Match, match_id)
    if not match:
        return jsonify({"error": f"Match '{match_id}' not found."}), 404
    return jsonify({"match": _serialize_match_detail(match)}), 200


@match_bp.get("/matches/<string:match_id>/balls")
def get_match_balls(match_id: str):
    """Exact contract: GET /api/matches/:id/balls?since=<seq> -> {"balls": [...]}."""
    match = db.session.get(Match, match_id)
    if not match:
        return jsonify({"error": f"Match '{match_id}' not found."}), 404

    since_raw = request.args.get("since", "0")
    try:
        since = max(0, int(since_raw))
    except (TypeError, ValueError):
        return jsonify({"error": "Query parameter 'since' must be a non-negative integer."}), 400

    limit_raw = request.args.get("limit", "500")
    try:
        limit = min(1000, max(1, int(limit_raw)))
    except (TypeError, ValueError):
        limit = 500

    balls = (
        Ball.query.filter(Ball.match_id == match_id, Ball.seq > since)
        .order_by(Ball.seq.asc())
        .limit(limit)
        .all()
    )
    return jsonify({"balls": [b.to_event_dict() for b in balls]}), 200
