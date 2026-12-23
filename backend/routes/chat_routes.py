"""Fan Chat & AI Moderation routes (M5)."""
from flask import Blueprint, request, jsonify, current_app
from backend.extensions import db
from backend.models import Match, ChatMessage
from backend.services.auth_service import require_auth, get_current_user
from backend.services.redis_service import check_rate_limit
from backend.services.moderation_service import moderate_message
from backend.sockets.chat_socket import broadcast_chat_message

chat_bp = Blueprint("chat", __name__, url_prefix="/api/matches")


@chat_bp.get("/<string:match_id>/chat")
def list_chat_messages(match_id: str):
    match = db.session.get(Match, match_id)
    if not match:
        return jsonify({"error": f"Match '{match_id}' not found."}), 404
    messages = (
        ChatMessage.query.filter_by(match_id=match_id, moderation_status="approved")
        .order_by(ChatMessage.created_at.desc())
        .limit(60)
        .all()
    )
    return jsonify({"messages": [m.to_dict() for m in reversed(messages)]}), 200


@chat_bp.post("/<string:match_id>/chat")
@require_auth
def post_chat_message(match_id: str):
    match = db.session.get(Match, match_id)
    if not match:
        return jsonify({"error": f"Match '{match_id}' not found."}), 404

    user = get_current_user()
    data = request.get_json(silent=True) or {}
    text = (data.get("text") or "").strip()

    if not text:
        return jsonify({"error": "Message text cannot be empty."}), 400
    if len(text) > 400:
        return jsonify({"error": "Message text must be 400 characters or fewer."}), 400

    # Cross-instance Redis-backed rate limiting: 5 messages per user per 10 seconds
    max_req = int(current_app.config.get("CHAT_RATE_LIMIT_MAX", 5))
    window_sec = int(current_app.config.get("CHAT_RATE_LIMIT_WINDOW_SECONDS", 10))
    allowed, remaining = check_rate_limit(f"chat:rl:{user.id}", max_req, window_sec)
    if not allowed:
        return jsonify({"error": "Rate limit exceeded: max 5 messages per 10 seconds."}), 429

    # AI moderation (Gemini + conservative strict fallback)
    mod_ok, mod_reason, mod_source = moderate_message(text)
    if not mod_ok:
        # Never broadcast rejected messages!
        return jsonify({
            "error": mod_reason,
            "moderation_status": "rejected",
            "moderation_source": mod_source,
        }), 422

    msg = ChatMessage(
        user_id=user.id,
        match_id=match_id,
        text=text,
        moderation_status="approved",
    )
    db.session.add(msg)
    db.session.commit()

    payload = msg.to_dict()
    broadcast_chat_message(match_id, payload)
    return jsonify({"message": payload, "remaining_quota": remaining}), 201
