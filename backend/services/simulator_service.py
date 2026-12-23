"""Simulator service for generating realistic cricket deliveries."""
import random
from datetime import datetime, timezone, timedelta
from backend.extensions import db
from backend.models import Match, SimulatorState
from backend.services.cricket_engine import DeliveryInput
from backend.services.scoring_service import record_delivery, reset_match_for_continuous_demo
from backend.services.redis_service import acquire_distributed_lock, release_distributed_lock

# Realistic weighted T20 outcome distribution
OUTCOME_WEIGHTS = [
    ("dot", 28),
    ("single", 30),
    ("double", 10),
    ("triple", 1),
    ("four", 12),
    ("six", 6),
    ("wide", 4),
    ("noball", 1),
    ("bye", 1),
    ("legbye", 2),
    ("wicket", 5),
]

WICKET_TYPES = ["caught", "bowled", "lbw", "runout", "stumped"]


def generate_random_delivery() -> DeliveryInput:
    labels = [x[0] for x in OUTCOME_WEIGHTS]
    weights = [x[1] for x in OUTCOME_WEIGHTS]
    outcome = random.choices(labels, weights=weights, k=1)[0]

    if outcome == "dot":
        return DeliveryInput(batter_runs=0)
    if outcome == "single":
        return DeliveryInput(batter_runs=1)
    if outcome == "double":
        return DeliveryInput(batter_runs=2)
    if outcome == "triple":
        return DeliveryInput(batter_runs=3)
    if outcome == "four":
        return DeliveryInput(batter_runs=4)
    if outcome == "six":
        return DeliveryInput(batter_runs=6)
    if outcome == "wide":
        return DeliveryInput(extra_runs=1, extras_type="wide")
    if outcome == "noball":
        extra_batter = random.choices([0, 1, 2, 4, 6], weights=[40, 30, 10, 15, 5], k=1)[0]
        return DeliveryInput(batter_runs=extra_batter, extra_runs=1, extras_type="noball")
    if outcome == "bye":
        return DeliveryInput(extra_runs=random.choice([1, 2]), extras_type="bye")
    if outcome == "legbye":
        return DeliveryInput(extra_runs=random.choice([1, 2, 4]), extras_type="legbye")
    return DeliveryInput(is_wicket=True, wicket_type=random.choice(WICKET_TYPES))


def acquire_simulator_db_lock(match_id: str, owner_id: str, ttl_seconds: int = 15) -> bool:
    """Acquire both Redis lock (if available) and DB-backed lease for single-owner safety."""
    if not acquire_distributed_lock(f"sim:lock:{match_id}", owner_id, ttl_seconds):
        return False

    now = datetime.now(timezone.utc)
    state = SimulatorState.query.filter_by(match_id=match_id).first()
    if not state:
        state = SimulatorState(
            match_id=match_id,
            is_running=True,
            owner_id=owner_id,
            lock_expires_at=now + timedelta(seconds=ttl_seconds),
        )
        db.session.add(state)
        db.session.commit()
        return True

    expires = state.lock_expires_at
    if expires and expires.tzinfo is None:
        expires = expires.replace(tzinfo=timezone.utc)

    if state.owner_id is None or state.owner_id == owner_id or expires is None or expires <= now:
        state.owner_id = owner_id
        state.is_running = True
        state.lock_expires_at = now + timedelta(seconds=ttl_seconds)
        db.session.commit()
        return True

    return False


def release_simulator_db_lock(match_id: str, owner_id: str) -> None:
    release_distributed_lock(f"sim:lock:{match_id}", owner_id)
    state = SimulatorState.query.filter_by(match_id=match_id).first()
    if state and state.owner_id == owner_id:
        state.owner_id = None
        state.is_running = False
        state.lock_expires_at = None
        db.session.commit()


def step_simulation(match_id: str, delivery: DeliveryInput | None = None, auto_restart_demo: bool = True) -> dict:
    """Execute one delivery step for the given match."""
    match = db.session.get(Match, match_id)
    if not match:
        raise ValueError(f"Match '{match_id}' not found.")

    if match.status == "completed":
        if auto_restart_demo and match_id == "demo":
            reset_match_for_continuous_demo(match_id)
        else:
            raise ValueError(f"Match '{match_id}' is already completed.")

    chosen = delivery if delivery is not None else generate_random_delivery()
    return record_delivery(match_id, chosen)
