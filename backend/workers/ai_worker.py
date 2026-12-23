"""Independent Asynchronous AI Commentary Worker.

Consumes jobs from the Redis queue (ai:jobs) so Gemini latency never blocks
live ball delivery.

Run separately:
    python -m backend.workers.ai_worker
"""
import signal
import time
import logging

from backend.app import create_app
from backend.services.redis_service import dequeue_ai_job
from backend.services.commentary_service import generate_ball_commentary
from backend.sockets.match_socket import broadcast_match_event

logger = logging.getLogger("ai_worker")

_stop = False


def _handle_signal(_sig, _frame):
    global _stop
    _stop = True


def run_ai_worker() -> None:
    signal.signal(signal.SIGINT, _handle_signal)
    signal.signal(signal.SIGTERM, _handle_signal)

    app = create_app()
    logger.info("Starting AI commentary worker...")

    with app.app_context():
        while not _stop:
            job = dequeue_ai_job(timeout=1)
            if not job:
                time.sleep(0.2)
                continue
            try:
                if job.get("type") == "commentary" and job.get("ball_id"):
                    payload = generate_ball_commentary(int(job["ball_id"]))
                    if payload:
                        broadcast_match_event(payload["matchId"], "commentary", payload)
                        logger.info("AI commentary broadcasted for seq=%s (%s)", payload["seq"], payload["source"])
            except Exception as exc:
                logger.exception("AI worker job failed (%s): %s", job, exc)

    logger.info("AI commentary worker stopped.")


if __name__ == "__main__":
    run_ai_worker()
