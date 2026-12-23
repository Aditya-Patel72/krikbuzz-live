"""Admin-only routes (M1 RBAC + Simulator control)."""
from flask import Blueprint, request, jsonify, current_app
from backend.extensions import db
from backend.models import Match, MatchEvent, SimulatorState, User
from backend.services.auth_service import require_roles
from backend.services.cricket_engine import DeliveryInput
from backend.services.simulator_service import step_simulation
from backend.services.leaderboard_service import get_match_leaderboard
from backend.services.commentary_service import generate_ball_commentary, generate_innings_summary
from backend.services.redis_service import enqueue_ai_job
from backend.sockets.match_socket import broadcast_ball_event, broadcast_match_event

admin_bp = Blueprint("admin", __name__, url_prefix="/api")


def _parse_optional_delivery(data: dict) -> DeliveryInput | None:
    if not data or not any(k in data for k in ("batter_runs", "extra_runs", "extras_type", "is_wicket", "wicket_type", "runs")):
        return None
    batter_runs = int(data.get("batter_runs", data.get("runs", 0)))
    extra_runs = int(data.get("extra_runs", 0))
    extras_type = data.get("extras_type") or None
    is_wicket = bool(data.get("is_wicket", False))
    wicket_type = data.get("wicket_type") or None
    return DeliveryInput(
        batter_runs=batter_runs,
        extra_runs=extra_runs,
        extras_type=extras_type,
        is_wicket=is_wicket,
        wicket_type=wicket_type,
    )


@admin_bp.post("/matches/<string:match_id>/simulate")
@require_roles("admin")
def simulate_delivery(match_id: str):
    """Admin-only endpoint to trigger a simulated delivery and broadcast it."""
    data = request.get_json(silent=True) or {}
    try:
        delivery = _parse_optional_delivery(data)
        outcome = step_simulation(match_id, delivery=delivery)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    ball_event = outcome["ball_event"]
    # Broadcast delivery immediately (never block on AI!)
    broadcast_ball_event(match_id, ball_event)

    # Emit updated leaderboard when an over completes
    if outcome["over_completed"]:
        broadcast_match_event(match_id, "leaderboard_update", {
            "matchId": match_id,
            "leaderboard": get_match_leaderboard(match_id),
        })

    # Queue AI commentary asynchronously (never blocks ball broadcast)
    enqueue_ai_job(
        {"type": "commentary", "ball_id": outcome["ball_id"], "match_id": match_id},
        dedup_key=f"ball:{outcome['ball_id']}",
    )

    if outcome["innings_completed"]:
        summary = generate_innings_summary(match_id, outcome["innings_number"])
        if summary:
            broadcast_match_event(match_id, "innings_summary", summary)

    return jsonify({
        "ball": ball_event,
        "over_completed": outcome["over_completed"],
        "innings_completed": outcome["innings_completed"],
        "match_completed": outcome["match_completed"],
    }), 200


@admin_bp.get("/admin/status")
@require_roles("admin")
def admin_status():
    matches = Match.query.all()
    sim_states = SimulatorState.query.all()
    recent_events = MatchEvent.query.order_by(MatchEvent.created_at.desc()).limit(25).all()
    user_count = User.query.count()
    return jsonify({
        "users_count": user_count,
        "matches": [m.to_dict() for m in matches],
        "simulators": [s.to_dict() for s in sim_states],
        "recent_events": [e.to_dict() for e in recent_events],
    }), 200


@admin_bp.post("/admin/simulator/<string:match_id>/toggle")
@require_roles("admin")
def toggle_simulator(match_id: str):
    match = db.session.get(Match, match_id)
    if not match:
        return jsonify({"error": f"Match '{match_id}' not found."}), 404
    data = request.get_json(silent=True) or {}
    state = SimulatorState.query.filter_by(match_id=match_id).first()
    if not state:
        state = SimulatorState(match_id=match_id, is_running=True)
        db.session.add(state)
    else:
        if "is_running" in data:
            state.is_running = bool(data["is_running"])
        else:
            state.is_running = not state.is_running
    db.session.commit()
    return jsonify({"simulator": state.to_dict()}), 200
