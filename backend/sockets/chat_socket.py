"""Real-time Fan Chat Socket.IO broadcast helpers (M5)."""
from backend.extensions import socketio


def broadcast_chat_message(match_id: str, message_dict: dict) -> None:
    """Broadcast an approved, persisted chat message to the match room."""
    socketio.emit("chat_message", message_dict, to=f"match:{match_id}")


def register_chat_socket_handlers() -> None:
    """Chat writes go through authenticated REST POST /api/matches/:id/chat
    for strict JWT, rate-limiting, and AI moderation enforcement before broadcast."""
    pass
