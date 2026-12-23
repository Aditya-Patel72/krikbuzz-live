"""Transactional scoring & persistence service.

Guarantees:
- Every delivery is persisted to MySQL with a unique increasing `seq` BEFORE broadcasting.
- Over transitions score predictions transactionally.
- Innings transitions and match results are accurately computed and stored.
"""
from sqlalchemy import func
from backend.extensions import db
from backend.models import Match, Innings, Ball, Player, MatchEvent, SimulatorState
from backend.services.cricket_engine import DeliveryInput, process_delivery
from backend.services.prediction_service import score_over_predictions


def _get_team_players(team_id: int) -> list[Player]:
    return Player.query.filter_by(team_id=team_id).order_by(Player.id.asc()).all()


def _pick_next_bowler(bowling_team_id: int, current_bowler_id: int | None) -> Player | None:
    players = _get_team_players(bowling_team_id)
    bowlers = [p for p in players if p.role in ("bowler", "allrounder")] or players
    if not bowlers:
        return None
    if current_bowler_id is None:
        return bowlers[0]
    ids = [b.id for b in bowlers]
    if current_bowler_id in ids:
        next_idx = (ids.index(current_bowler_id) + 1) % len(bowlers)
        return bowlers[next_idx]
    return bowlers[0]


def get_next_seq(match_id: str) -> int:
    max_seq = db.session.query(func.max(Ball.seq)).filter_by(match_id=match_id).scalar()
    return (max_seq or 0) + 1


def deterministic_commentary(ball: Ball, striker_name: str, bowler_name: str) -> str:
    """Grounded, deterministic fallback commentary derived strictly from ball data."""
    label = f"{ball.over_number}.{ball.ball_number}"
    if ball.is_wicket:
        wt = (ball.wicket_type or "out").replace("_", " ").upper()
        return f"[{label}] WICKET! {bowler_name} dismisses {striker_name} ({wt})! Score: {ball.score_after}/{ball.wickets_after}."
    if ball.extras_type == "wide":
        return f"[{label}] Wide ball from {bowler_name}. {ball.extra_runs} extra run(s) added. Score: {ball.score_after}/{ball.wickets_after}."
    if ball.extras_type == "noball":
        return f"[{label}] No-ball from {bowler_name}! {ball.total_runs} run(s) off the delivery. Score: {ball.score_after}/{ball.wickets_after}."
    if ball.extras_type in ("bye", "legbye"):
        etype = "leg bye" if ball.extras_type == "legbye" else "bye"
        return f"[{label}] {ball.extra_runs} {etype}(s) taken off {bowler_name}. Score: {ball.score_after}/{ball.wickets_after}."
    if ball.batter_runs == 6:
        return f"[{label}] SIX! {striker_name} launches {bowler_name} over the ropes! Score: {ball.score_after}/{ball.wickets_after}."
    if ball.batter_runs == 4:
        return f"[{label}] FOUR! Crisp boundary by {striker_name} off {bowler_name}! Score: {ball.score_after}/{ball.wickets_after}."
    if ball.batter_runs == 0:
        return f"[{label}] Dot ball. Tight delivery from {bowler_name} to {striker_name}."
    return f"[{label}] {striker_name} picks up {ball.batter_runs} run(s) off {bowler_name}. Score: {ball.score_after}/{ball.wickets_after}."


def record_delivery(match_id: str, delivery: DeliveryInput) -> dict:
    """Persist a single delivery transactionally and return broadcast payload + metadata.

    Returns dict with keys:
      - ball_event: canonical event dict
      - ball_id: DB id
      - over_completed: bool
      - completed_over: int | None
      - prediction_results: list[dict]
      - innings_completed: bool
      - match_completed: bool
      - innings_number: int
    """
    match = db.session.get(Match, match_id)
    if not match:
        raise ValueError(f"Match '{match_id}' not found.")

    innings = (
        Innings.query.filter_by(match_id=match_id, innings_number=match.current_innings)
        .first()
    )
    if not innings:
        raise ValueError(f"Innings {match.current_innings} not found for match '{match_id}'.")
    if innings.status == "completed":
        raise ValueError("Current innings is already completed.")

    batting_players = _get_team_players(innings.batting_team_id)
    if not innings.striker_id and batting_players:
        innings.striker_id = batting_players[0].id
    if not innings.non_striker_id and len(batting_players) > 1:
        innings.non_striker_id = batting_players[1].id
    if not innings.bowler_id:
        bowler = _pick_next_bowler(innings.bowling_team_id, None)
        innings.bowler_id = bowler.id if bowler else None

    striker = db.session.get(Player, innings.striker_id) if innings.striker_id else None
    bowler = db.session.get(Player, innings.bowler_id) if innings.bowler_id else None

    result = process_delivery(
        delivery=delivery,
        current_total_runs=innings.total_runs,
        current_legal_balls=innings.legal_balls,
    )

    seq = get_next_seq(match_id)

    innings.total_runs += result.total_runs
    innings.legal_balls = result.legal_balls_after
    if result.is_wicket:
        innings.wickets = min(10, innings.wickets + 1)

    ball = Ball(
        match_id=match_id,
        innings_id=innings.id,
        seq=seq,
        over_number=result.over_number,
        ball_number=result.ball_number,
        striker_id=innings.striker_id,
        non_striker_id=innings.non_striker_id,
        bowler_id=innings.bowler_id,
        batter_runs=result.batter_runs,
        extra_runs=result.extra_runs,
        extras_type=result.extras_type,
        total_runs=result.total_runs,
        is_legal=result.is_legal,
        is_wicket=result.is_wicket,
        wicket_type=result.wicket_type,
        score_after=innings.total_runs,
        wickets_after=innings.wickets,
        overs_after=result.overs_after,
    )
    ball.commentary = deterministic_commentary(
        ball,
        striker.name if striker else "Batter",
        bowler.name if bowler else "Bowler",
    )
    db.session.add(ball)

    # Update striker / non-striker / bowler for NEXT delivery
    if result.is_wicket and innings.wickets < 10:
        if innings.next_batter_index < len(batting_players):
            innings.striker_id = batting_players[innings.next_batter_index].id
            innings.next_batter_index += 1
    if result.should_rotate_strike and innings.non_striker_id:
        innings.striker_id, innings.non_striker_id = innings.non_striker_id, innings.striker_id

    if result.over_completed:
        next_bowler = _pick_next_bowler(innings.bowling_team_id, innings.bowler_id)
        if next_bowler:
            innings.bowler_id = next_bowler.id

    # Update simulator state sequence
    sim_state = SimulatorState.query.filter_by(match_id=match_id).first()
    if sim_state:
        sim_state.current_seq = seq

    # Build event payload and persist MatchEvent
    event_payload = {
        "type": "ball",
        "seq": seq,
        "matchId": match_id,
        "innings": innings.innings_number,
        "over": result.over_number,
        "ball": result.ball_number,
        "runs": result.total_runs,
        "batterRuns": result.batter_runs,
        "extraRuns": result.extra_runs,
        "extrasType": result.extras_type,
        "isLegal": result.is_legal,
        "isWicket": result.is_wicket,
        "wicketType": result.wicket_type,
        "totalScore": innings.total_runs,
        "wickets": innings.wickets,
        "overs": result.overs_after,
        "striker": striker.name if striker else "Batter",
        "bowler": bowler.name if bowler else "Bowler",
        "commentary": ball.commentary,
    }
    db.session.add(MatchEvent(match_id=match_id, seq=seq, event_type="ball", payload=event_payload))

    # Score predictions when an over completes
    prediction_results = []
    completed_over = None
    if result.over_completed:
        completed_over = result.over_number
        db.session.flush()
        prediction_results = score_over_predictions(match_id, innings.innings_number, completed_over)

    # Check innings completion (all out or overs finished or target chased)
    max_legal_balls = match.total_overs * 6
    target_chased = (
        innings.innings_number == 2
        and innings.target is not None
        and innings.total_runs >= innings.target
    )
    innings_completed = (
        innings.wickets >= 10
        or innings.legal_balls >= max_legal_balls
        or target_chased
    )
    match_completed = False

    if innings_completed:
        innings.status = "completed"
        if innings.innings_number == 1:
            # Start innings 2
            existing_inn2 = Innings.query.filter_by(match_id=match_id, innings_number=2).first()
            if not existing_inn2:
                team2_batters = _get_team_players(innings.bowling_team_id)
                bowler2 = _pick_next_bowler(innings.batting_team_id, None)
                inn2 = Innings(
                    match_id=match_id,
                    innings_number=2,
                    batting_team_id=innings.bowling_team_id,
                    bowling_team_id=innings.batting_team_id,
                    total_runs=0,
                    wickets=0,
                    legal_balls=0,
                    target=innings.total_runs + 1,
                    status="in_progress",
                    striker_id=team2_batters[0].id if team2_batters else None,
                    non_striker_id=team2_batters[1].id if len(team2_batters) > 1 else None,
                    bowler_id=bowler2.id if bowler2 else None,
                    next_batter_index=2,
                )
                db.session.add(inn2)
            match.current_innings = 2
        else:
            match_completed = True
            match.status = "completed"
            inn1 = Innings.query.filter_by(match_id=match_id, innings_number=1).first()
            if inn1:
                if innings.total_runs > inn1.total_runs:
                    match.winner_team_id = innings.batting_team_id
                    wkts_left = 10 - innings.wickets
                    team_name = innings.batting_team.short_name if innings.batting_team else "Chasing team"
                    match.result_text = f"{team_name} won by {wkts_left} wickets"
                elif innings.total_runs < inn1.total_runs:
                    match.winner_team_id = inn1.batting_team_id
                    margin = inn1.total_runs - innings.total_runs
                    team_name = inn1.batting_team.short_name if inn1.batting_team else "Defending team"
                    match.result_text = f"{team_name} won by {margin} runs"
                else:
                    match.result_text = "Match tied"

    db.session.commit()
    event_payload["timestamp"] = ball.created_at.isoformat() if ball.created_at else None

    return {
        "ball_event": event_payload,
        "ball_id": ball.id,
        "over_completed": result.over_completed,
        "completed_over": completed_over,
        "prediction_results": prediction_results,
        "innings_completed": innings_completed,
        "innings_number": innings.innings_number,
        "match_completed": match_completed,
    }


def reset_match_for_continuous_demo(match_id: str) -> None:
    """Safely restart demo innings after match completion while keeping seq strictly increasing."""
    match = db.session.get(Match, match_id)
    if not match:
        return
    # Delete old innings 2 only if we reset? Better: only reset innings counters and start fresh match state
    # while keeping Balls' seq strictly increasing? Actually resetting a continuous demo starts a fresh game
    # only when explicitly triggered by the demo simulator loop.
    inn1 = Innings.query.filter_by(match_id=match_id, innings_number=1).first()
    inn2 = Innings.query.filter_by(match_id=match_id, innings_number=2).first()
    if inn2:
        db.session.delete(inn2)
        db.session.flush()
    if inn1:
        batters = _get_team_players(inn1.batting_team_id)
        bowler = _pick_next_bowler(inn1.bowling_team_id, None)
        inn1.total_runs = 0
        inn1.wickets = 0
        inn1.legal_balls = 0
        inn1.status = "in_progress"
        inn1.target = None
        inn1.striker_id = batters[0].id if batters else None
        inn1.non_striker_id = batters[1].id if len(batters) > 1 else None
        inn1.bowler_id = bowler.id if bowler else None
        inn1.next_batter_index = 2
        inn1.summary_text = None
        inn1.summary_highlights = None
    match.current_innings = 1
    match.status = "live"
    match.winner_team_id = None
    match.result_text = None
    db.session.commit()
