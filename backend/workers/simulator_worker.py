"""Independent Live Demo Simulator Worker.

Run separately from the Flask web server:
    python -m backend.workers.simulator_worker

Features:
- Generates a new delivery every SIMULATOR_INTERVAL_SECONDS (default 2.5s)
- Uses Redis + DB-backed distributed lock with TTL and ownership verification
  so multiple worker replicas never generate duplicate balls
- Safe to restart after crashes (resumes from persisted DB state)
- Publishes live events through Flask-SocketIO (with Redis message queue in production)
- Queues AI commentary jobs asynchronously so deliveries are never blocked
"""
import os
import signal
import socket
import time
import logging
import uuid

from backend.app import create_app
from backend.extensions import db
from backend.models import SimulatorState
from backend.seed import seed_database
from backend.services.simulator_service import (
    acquire_simulator_db_lock,
    release_simulator_db_lock,
    step_simulation,
)
from backend.services.leaderboard_service import get_match_leaderboard
from backend.services.commentary_service import generate_innings_summary
from backend.services.redis_service import enqueue_ai_job
from backend.sockets.match_socket import broadcast_ball_event, broadcast_match_event

logger = logging.getLogger("simulator_worker")

_stop = False


def _handle_signal(_sig, _frame):
    global _stop
    logger.info("Shutdown signal received; stopping simulator worker gracefully...")
    _stop = True


def run_worker() -> None:
    signal.signal(signal.SIGINT, _handle_signal)
    signal.signal(signal.SIGTERM, _handle_signal)

    app = create_app()
    match_id = app.config.get("DEMO_MATCH_ID", "demo")
    interval = float(app.config.get("SIMULATOR_INTERVAL_SECONDS", 2.5))
    ttl = int(app.config.get("SIMULATOR_LOCK_TTL_SECONDS", 15))
    owner_id = f"{socket.gethostname()}-{os.getpid()}-{uuid.uuid4().hex[:8]}"

    logger.info("Starting simulator worker owner=%s match=%s interval=%.1fs", owner_id, match_id, interval)

    with app.app_context():
        try:
            seed_database()
        except Exception as exc:
            logger.warning("Seed check during worker startup: %s", exc)
        try:
            while not _stop:
                if not acquire_simulator_db_lock(match_id, owner_id, ttl_seconds=ttl):
                    logger.debug("Another worker holds lock for match=%s; waiting...", match_id)
                    time.sleep(interval)
                    continue

                state = SimulatorState.query.filter_by(match_id=match_id).first()
                if state and not state.is_running:
                    time.sleep(1.0)
                    continue

                try:
                    outcome = step_simulation(match_id, auto_restart_demo=True)
                    ball_event = outcome["ball_event"]
                    broadcast_ball_event(match_id, ball_event)
                    logger.info(
                        "Match=%s seq=%s %s/%s (%s) runs=%s",
                        match_id,
                        ball_event["seq"],
                        ball_event["totalScore"],
                        ball_event["wickets"],
                        ball_event["overs"],
                        ball_event["runs"],
                    )

                    if outcome["over_completed"]:
                        broadcast_match_event(match_id, "leaderboard_update", {
                            "matchId": match_id,
                            "leaderboard": get_match_leaderboard(match_id),
                        })

                    enqueue_ai_job(
                        {"type": "commentary", "ball_id": outcome["ball_id"], "match_id": match_id},
                        dedup_key=f"ball:{outcome['ball_id']}",
                    )

                    if outcome["innings_completed"]:
                        summary = generate_innings_summary(match_id, outcome["innings_number"])
                        if summary:
                            broadcast_match_event(match_id, "innings_summary", summary)
                except Exception as exc:
                    db.session.rollback()
                    logger.exception("Simulator step failed: %s", exc)

                time.sleep(interval)
        finally:
            release_simulator_db_lock(match_id, owner_id)
            logger.info("Simulator worker stopped and lock released.")


if __name__ == "__main__":
    run_worker()
