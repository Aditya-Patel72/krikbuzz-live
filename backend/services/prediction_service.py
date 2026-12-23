"""Over prediction service (M4).

Rules:
- Buckets: ["0-5", "6-10", "11+"]
- One prediction per user per match, innings, and over.
- Locked as soon as the target over starts (i.e. current legal_balls >= over * 6).
- Scoring compares BUCKET INDICES (never text strings):
    * Exact match (|diff| == 0): 10 points
    * Adjacent bucket (|diff| == 1): 3 points
    * Miss (|diff| >= 2): 0 points
"""
from sqlalchemy.exc import IntegrityError
from backend.extensions import db
from backend.models import Match, Innings, Ball, Prediction
from backend.services.cricket_engine import get_run_bucket

BUCKETS = ["0-5", "6-10", "11+"]
BUCKET_INDEX = {b: i for i, b in enumerate(BUCKETS)}


def calculate_bucket_points(predicted_bucket: str, actual_bucket: str) -> int:
    """Compare bucket indices to compute prediction points."""
    p_idx = BUCKET_INDEX.get(predicted_bucket)
    a_idx = BUCKET_INDEX.get(actual_bucket)
    if p_idx is None or a_idx is None:
        return 0
    diff = abs(p_idx - a_idx)
    if diff == 0:
        return 10
    if diff == 1:
        return 3
    return 0


def submit_prediction(
    user_id: int,
    match_id: str,
    innings_number: int,
    over_number: int,
    bucket: str,
) -> tuple[Prediction | None, str | None, int]:
    """Validate and persist a fan's prediction transactionally."""
    if bucket not in BUCKET_INDEX:
        return None, f"Invalid bucket '{bucket}'. Allowed: {', '.join(BUCKETS)}.", 400
    if not isinstance(innings_number, int) or innings_number not in (1, 2):
        return None, "Innings must be 1 or 2.", 400
    if not isinstance(over_number, int) or over_number < 0:
        return None, "Over must be a non-negative integer.", 400

    match = db.session.get(Match, match_id)
    if not match:
        return None, f"Match '{match_id}' not found.", 404
    if over_number >= match.total_overs:
        return None, f"Over {over_number} exceeds match limit ({match.total_overs} overs).", 400

    if innings_number < match.current_innings:
        return None, "Cannot predict on a completed innings.", 409

    innings = Innings.query.filter_by(match_id=match_id, innings_number=innings_number).first()
    if innings:
        if innings.status == "completed":
            return None, "Cannot predict on a completed innings.", 409
        # Lock as soon as the over starts:
        # e.g. over 0 starts at legal_balls == 0? Wait: once ANY ball is bowled in over N,
        # OR for current/past overs where legal_balls > over_number * 6 (or >= if strict).
        # Requirement: "Lock when an over starts. Reject late predictions."
        current_over_started = innings.legal_balls // 6
        if over_number < current_over_started:
            return None, f"Over {over_number} has already completed and is locked.", 409
        if over_number == current_over_started:
            # Check if any delivery (including wide/noball) has been bowled in this over
            balls_in_over = Ball.query.filter_by(
                match_id=match_id, innings_id=innings.id, over_number=over_number
            ).count()
            if balls_in_over > 0 or innings.legal_balls >= over_number * 6:
                return None, f"Over {over_number} has already started and predictions are locked.", 409

    existing = Prediction.query.filter_by(
        user_id=user_id,
        match_id=match_id,
        innings_number=innings_number,
        over_number=over_number,
    ).first()
    if existing:
        return None, "Duplicate prediction: you already predicted for this over.", 409

    pred = Prediction(
        user_id=user_id,
        match_id=match_id,
        innings_number=innings_number,
        over_number=over_number,
        bucket=bucket,
    )
    db.session.add(pred)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return None, "Duplicate prediction: you already predicted for this over.", 409
    return pred, None, 201


def score_over_predictions(match_id: str, innings_number: int, over_number: int) -> list[dict]:
    """Transactionally score all unscored predictions for a completed over."""
    innings = Innings.query.filter_by(match_id=match_id, innings_number=innings_number).first()
    if not innings:
        return []

    balls = Ball.query.filter_by(
        match_id=match_id, innings_id=innings.id, over_number=over_number
    ).all()
    if not balls:
        return []

    actual_runs = sum(b.total_runs for b in balls)
    actual_bucket = get_run_bucket(actual_runs)

    preds = Prediction.query.filter_by(
        match_id=match_id,
        innings_number=innings_number,
        over_number=over_number,
        points=None,
    ).all()

    scored = []
    for pred in preds:
        pts = calculate_bucket_points(pred.bucket, actual_bucket)
        pred.actual_runs = actual_runs
        pred.actual_bucket = actual_bucket
        pred.points = pts
        scored.append(pred.to_dict())

    return scored
