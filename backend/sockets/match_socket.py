"""Real-time Match Socket.IO handlers with lossless replay/live transition (M3).

Configured with Socket.IO path='/ws' so clients connect to:
  /ws?matchId=demo&since=0

Reconnect algorithm (prevents dropping or duplicating balls):
1. Join the match room FIRST so no live events are missed.
2. Mark the client's sid as currently replaying (buffering live events).
3. Capture DB high-water mark sequence (max seq currently committed).
4. Query all persisted balls with since < seq <= high_water in ASC order.
5. Emit those historical balls directly to this client.
6. Flush buffered live events with seq > high_water in ASC order (deduplicated).
7. Resume normal live streaming for this client.
"""
import logging
import threading
from flask import request
from flask_socketio import join_room, leave_room, emit
from sqlalchemy import func
from backend.extensions import db, socketio
from backend.models import Ball

logger = logging.getLogger(__name__)

# Per-sid replay buffers & last-seen seq tracking
_buffer_lock = threading.Lock()
_replaying_sids: dict[str, dict] = {}  # sid -> {"match_id": str, "buffer": list[dict]}
_room_sids: dict[str, set[str]] = {}   # match_id -> set of sids


def _get_high_water_seq(match_id: str) -> int:
    val = db.session.query(func.max(Ball.seq)).filter_by(match_id=match_id).scalar()
    return int(val or 0)


def _replay_for_sid(sid: str, match_id: str, since: int) -> None:
    room = f"match:{match_id}"
    join_room(room)

    with _buffer_lock:
        _replaying_sids[sid] = {"match_id": match_id, "buffer": []}
        _room_sids.setdefault(match_id, set()).add(sid)

    try:
        # Capture high-water mark AFTER subscribing to the live room
        high_water = _get_high_water_seq(match_id)

        # Fetch historical deliveries in ascending seq order
        historical_balls = (
            Ball.query.filter(
                Ball.match_id == match_id,
                Ball.seq > since,
                Ball.seq <= high_water,
            )
            .order_by(Ball.seq.asc())
            .all()
        )

        seen_seqs: set[int] = set()
        for ball in historical_balls:
            payload = ball.to_event_dict()
            seen_seqs.add(payload["seq"])
            emit("ball", payload, to=sid)

        # Flush any buffered live events strictly greater than high_water
        with _buffer_lock:
            state = _replaying_sids.pop(sid, {"buffer": []})
            buffered = sorted(state["buffer"], key=lambda e: e.get("seq", 0))

        for evt in buffered:
            seq = evt.get("seq")
            if seq is not None and seq > high_water and seq not in seen_seqs:
                seen_seqs.add(seq)
                emit("ball", evt, to=sid)

        emit("synced", {"matchId": match_id, "highWater": high_water, "replayed": len(seen_seqs)}, to=sid)
    except Exception as exc:
        logger.exception("Replay error for sid=%s match=%s: %s", sid, match_id, exc)
        with _buffer_lock:
            _replaying_sids.pop(sid, None)


def broadcast_ball_event(match_id: str, event_payload: dict) -> None:
    """Broadcast a persisted ball event to all match subscribers, buffering replaying clients."""
    room = f"match:{match_id}"
    with _buffer_lock:
        for sid in list(_room_sids.get(match_id, set())):
            if sid in _replaying_sids and _replaying_sids[sid]["match_id"] == match_id:
                _replaying_sids[sid]["buffer"].append(event_payload)
    socketio.emit("ball", event_payload, to=room)


def broadcast_match_event(match_id: str, event_name: str, payload: dict) -> None:
    """Broadcast commentary, leaderboard updates, innings summaries, etc."""
    socketio.emit(event_name, payload, to=f"match:{match_id}")


def register_match_socket_handlers() -> None:
    @socketio.on("connect")
    def handle_connect():
        match_id = request.args.get("matchId") or request.args.get("match_id")
        since_raw = request.args.get("since", "0")
        try:
            since = max(0, int(since_raw))
        except (TypeError, ValueError):
            since = 0

        if match_id:
            _replay_for_sid(request.sid, match_id, since)

    @socketio.on("subscribe")
    def handle_subscribe(data):
        data = data or {}
        match_id = data.get("matchId") or data.get("match_id") or "demo"
        try:
            since = max(0, int(data.get("since", 0)))
        except (TypeError, ValueError):
            since = 0
        _replay_for_sid(request.sid, match_id, since)

    @socketio.on("unsubscribe")
    def handle_unsubscribe(data):
        data = data or {}
        match_id = data.get("matchId") or data.get("match_id")
        if match_id:
            leave_room(f"match:{match_id}")
            with _buffer_lock:
                if match_id in _room_sids:
                    _room_sids[match_id].discard(request.sid)

    @socketio.on("disconnect")
    def handle_disconnect():
        sid = request.sid
        with _buffer_lock:
            _replaying_sids.pop(sid, None)
            for sids in _room_sids.values():
                sids.discard(sid)
