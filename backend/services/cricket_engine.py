"""Pure, deterministic Cricket Scoring Engine (M2).

Handles all delivery types:
- Dot ball (0), Single (1), Double (2), Triple (3), Four (4), Six (6)
- Wide (extra, NOT a legal ball)
- No-ball (extra, NOT a legal ball; may include batter runs)
- Bye (extra, IS a legal ball)
- Leg bye (extra, IS a legal ball)
- Wickets: bowled, caught, runout, lbw, stumped (runout can occur with runs)

Key rules:
- Run Rate = (Total Runs * 6) / Legal Balls  (never decimal overs!)
- Overs display = f"{legal_balls // 6}.{legal_balls % 6}"
- Bowler conceded runs include batter runs + wides + no-balls (NOT byes / leg byes).
"""
from dataclasses import dataclass

VALID_EXTRAS = {None, "wide", "noball", "bye", "legbye"}
VALID_WICKETS = {None, "bowled", "caught", "runout", "lbw", "stumped"}


@dataclass(frozen=True)
class DeliveryInput:
    batter_runs: int = 0
    extra_runs: int = 0
    extras_type: str | None = None
    is_wicket: bool = False
    wicket_type: str | None = None

    def validate(self) -> None:
        if self.batter_runs < 0 or self.batter_runs > 6:
            raise ValueError(f"Invalid batter_runs: {self.batter_runs}")
        if self.extra_runs < 0 or self.extra_runs > 6:
            raise ValueError(f"Invalid extra_runs: {self.extra_runs}")
        if self.extras_type not in VALID_EXTRAS:
            raise ValueError(f"Invalid extras_type: {self.extras_type}")
        if self.is_wicket and self.wicket_type not in VALID_WICKETS - {None}:
            raise ValueError(f"Invalid wicket_type: {self.wicket_type}")
        if not self.is_wicket and self.wicket_type is not None:
            raise ValueError("wicket_type supplied while is_wicket is False")
        if self.extras_type == "wide" and self.batter_runs > 0:
            raise ValueError("Wide cannot have batter_runs; use extra_runs")
        if self.extras_type in ("bye", "legbye") and self.batter_runs > 0:
            raise ValueError("Byes/leg byes cannot have batter_runs; use extra_runs")


@dataclass(frozen=True)
class DeliveryResult:
    batter_runs: int
    extra_runs: int
    extras_type: str | None
    total_runs: int
    bowler_runs: int
    is_legal: bool
    is_wicket: bool
    wicket_type: str | None
    should_rotate_strike: bool
    over_number: int
    ball_number: int
    legal_balls_after: int
    overs_after: str
    run_rate_after: float
    over_completed: bool


def format_overs(legal_balls: int) -> str:
    """Convert legal balls count to cricket overs notation (e.g. 76 -> '12.4')."""
    if legal_balls < 0:
        raise ValueError("legal_balls cannot be negative")
    return f"{legal_balls // 6}.{legal_balls % 6}"


def calculate_run_rate(total_runs: int, legal_balls: int) -> float:
    """Exact cricket run rate: (Total Runs * 6) / Legal Balls."""
    if legal_balls <= 0:
        return 0.0
    return round((total_runs * 6) / legal_balls, 2)


def calculate_required_run_rate(runs_required: int, legal_balls_remaining: int) -> float | None:
    """Exact required run rate."""
    if runs_required <= 0:
        return 0.0
    if legal_balls_remaining <= 0:
        return None
    return round((runs_required * 6) / legal_balls_remaining, 2)


def get_run_bucket(over_runs: int) -> str:
    """Map total runs scored in an over to its prediction bucket."""
    if over_runs <= 5:
        return "0-5"
    if over_runs <= 10:
        return "6-10"
    return "11+"


def process_delivery(
    delivery: DeliveryInput,
    current_total_runs: int,
    current_legal_balls: int,
) -> DeliveryResult:
    """Apply a single delivery to current innings totals and compute exact outcome."""
    delivery.validate()

    # Legal delivery check: wides and no-balls do NOT increment legal ball count.
    is_legal = delivery.extras_type not in ("wide", "noball")

    # Normalize minimum penalty extra for wide / no-ball.
    extra_runs = delivery.extra_runs
    if delivery.extras_type in ("wide", "noball") and extra_runs == 0:
        extra_runs = 1

    total_runs = delivery.batter_runs + extra_runs

    # Bowler concedes batter runs + wides + no-balls (NOT byes or leg byes).
    if delivery.extras_type in ("bye", "legbye"):
        bowler_runs = 0
    else:
        bowler_runs = total_runs

    # Over & ball indices (0-indexed over_number, 1..6 legal ball_number within over).
    over_number = current_legal_balls // 6
    if is_legal:
        legal_balls_after = current_legal_balls + 1
        ball_number = (current_legal_balls % 6) + 1
        over_completed = (legal_balls_after % 6 == 0)
    else:
        legal_balls_after = current_legal_balls
        ball_number = current_legal_balls % 6
        over_completed = False

    new_total_runs = current_total_runs + total_runs
    overs_after = format_overs(legal_balls_after)
    run_rate_after = calculate_run_rate(new_total_runs, legal_balls_after)

    # Strike rotates on odd runs scored off the bat, byes, or leg byes (and on over end).
    runs_for_rotation = delivery.batter_runs
    if delivery.extras_type in ("bye", "legbye"):
        runs_for_rotation = extra_runs
    should_rotate_strike = (runs_for_rotation % 2 == 1)
    if over_completed:
        should_rotate_strike = not should_rotate_strike

    return DeliveryResult(
        batter_runs=delivery.batter_runs,
        extra_runs=extra_runs,
        extras_type=delivery.extras_type,
        total_runs=total_runs,
        bowler_runs=bowler_runs,
        is_legal=is_legal,
        is_wicket=delivery.is_wicket,
        wicket_type=delivery.wicket_type,
        should_rotate_strike=should_rotate_strike,
        over_number=over_number,
        ball_number=ball_number,
        legal_balls_after=legal_balls_after,
        overs_after=overs_after,
        run_rate_after=run_rate_after,
        over_completed=over_completed,
    )
