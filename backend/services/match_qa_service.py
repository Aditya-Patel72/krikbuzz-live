"""Grounded Ask the Match AI service (M6b).

CRITICAL ANTI-HALLUCINATION DESIGN:
1. Query MySQL for verified match data.
2. Compute ALL numbers deterministically in Python / SQL.
3. Return deterministic templates for factual statistical queries so numbers can
   never be hallucinated.
4. Optionally ask Gemini ONLY to rephrase verified facts when helpful.
5. Clearly refuse unsupported or off-topic questions.
"""
import re
from sqlalchemy import func
from backend.extensions import db
from backend.models import Match, Innings, Ball, Player
from backend.services.ai_service import generate_text, is_ai_configured


def _compute_batter_runs(innings_id: int, player_id: int) -> tuple[int, int]:
    row = (
        db.session.query(
            func.coalesce(func.sum(Ball.batter_runs), 0),
            func.coalesce(func.sum(db.case((Ball.extras_type == "wide", 0), else_=1)), 0),
        )
        .filter(Ball.innings_id == innings_id, Ball.striker_id == player_id)
        .first()
    )
    return int(row[0] or 0), int(row[1] or 0)


def _get_top_scorer(innings_id: int) -> tuple[str, int, int] | None:
    row = (
        db.session.query(
            Player.name,
            func.sum(Ball.batter_runs).label("runs"),
            func.sum(db.case((Ball.extras_type == "wide", 0), else_=1)).label("balls"),
        )
        .join(Ball, Ball.striker_id == Player.id)
        .filter(Ball.innings_id == innings_id)
        .group_by(Player.id, Player.name)
        .order_by(func.sum(Ball.batter_runs).desc())
        .first()
    )
    if not row:
        return None
    return row.name, int(row.runs or 0), int(row.balls or 0)


def _get_previous_over_summary(innings: Innings) -> tuple[int, int, int, list[str]] | None:
    current_over = innings.legal_balls // 6
    target_over = current_over - 1 if (innings.legal_balls % 6 == 0 and current_over > 0) else current_over - 1
    if target_over < 0:
        # Use current over if any balls exist
        target_over = 0
    balls = (
        Ball.query.filter_by(innings_id=innings.id, over_number=target_over)
        .order_by(Ball.seq.asc())
        .all()
    )
    if not balls:
        return None
    total_runs = sum(b.total_runs for b in balls)
    wickets = sum(1 for b in balls if b.is_wicket)
    events = []
    for b in balls:
        if b.is_wicket:
            events.append("W")
        elif b.extras_type == "wide":
            events.append(f"{b.extra_runs}Wd")
        elif b.extras_type == "noball":
            events.append(f"{b.total_runs}Nb")
        elif b.extras_type in ("bye", "legbye"):
            events.append(f"{b.extra_runs}{b.extras_type[0].upper()}")
        else:
            events.append(str(b.batter_runs))
    return target_over, total_runs, wickets, events


def answer_match_question(match_id: str, question: str) -> dict:
    """Answer a fan question strictly from stored match records."""
    clean_q = (question or "").strip()
    if not clean_q:
        return {
            "answer": "Please ask a question about the current match (e.g., 'What is the current score?').",
            "grounded": False,
            "source": "validation",
        }

    match = db.session.get(Match, match_id)
    if not match:
        return {
            "answer": f"Match '{match_id}' could not be found in the database.",
            "grounded": False,
            "source": "not_found",
        }

    innings = Innings.query.filter_by(match_id=match_id, innings_number=match.current_innings).first()
    if not innings:
        return {
            "answer": "Match data is not yet available for this match.",
            "grounded": False,
            "source": "insufficient_data",
        }

    total_balls = Ball.query.filter_by(innings_id=innings.id).count()
    q = clean_q.lower()
    batting_team = innings.batting_team.name if innings.batting_team else "Batting team"
    bowling_team = innings.bowling_team.name if innings.bowling_team else "Bowling team"

    answer: str | None = None
    verified_fact: str | None = None

    # 1. Top scorer
    if "top scorer" in q or "highest scorer" in q or "most runs" in q or "leading scorer" in q:
        top = _get_top_scorer(innings.id)
        if not top:
            return {
                "answer": "No deliveries have been bowled yet, so there is no top scorer data available.",
                "grounded": True,
                "source": "database",
            }
        name, runs, balls = top
        verified_fact = f"{name} is the top scorer with {runs} runs off {balls} balls in the current innings."
        answer = verified_fact

    # 2. Striker runs
    elif "striker" in q and ("run" in q or "score" in q or "batting" in q):
        if not innings.striker:
            return {
                "answer": "Current striker data is unavailable.",
                "grounded": True,
                "source": "database",
            }
        runs, balls = _compute_batter_runs(innings.id, innings.striker.id)
        verified_fact = f"{innings.striker.name} (striker) has scored {runs} runs off {balls} balls."
        answer = verified_fact

    # 3. Current bowler
    elif "current bowler" in q or "who is bowling" in q or ("bowler" in q and "who" in q):
        if not innings.bowler:
            return {
                "answer": "Current bowler data is unavailable.",
                "grounded": True,
                "source": "database",
            }
        verified_fact = f"{innings.bowler.name} ({bowling_team}) is the current bowler."
        answer = verified_fact

    # 4. Run rate
    elif "run rate" in q or re.search(r"\brr\b", q):
        verified_fact = f"The current run rate for {batting_team} is {innings.run_rate:.2f} runs per over ({innings.total_runs} runs in {innings.overs_display} overs)."
        answer = verified_fact

    # 5. Wickets
    elif "wicket" in q:
        verified_fact = f"{innings.wickets} wicket(s) have fallen so far in innings {innings.innings_number} ({batting_team}: {innings.total_runs}/{innings.wickets})."
        answer = verified_fact

    # 6. Previous / last over
    elif "previous over" in q or "last over" in q:
        summary = _get_previous_over_summary(innings)
        if not summary:
            return {
                "answer": "Not enough deliveries have been bowled yet to summarize a previous over.",
                "grounded": True,
                "source": "database",
            }
        over_idx, ov_runs, ov_wkts, events = summary
        if "how many runs" in q or "produce" in q:
            verified_fact = f"Over {over_idx + 1} produced {ov_runs} run(s) and {ov_wkts} wicket(s) ({' '.join(events)})."
        else:
            verified_fact = f"In Over {over_idx + 1}, {batting_team} scored {ov_runs} run(s) for {ov_wkts} wicket(s). Ball-by-ball: {' '.join(events)}."
        answer = verified_fact

    # 7. Batting team
    elif "which team is batting" in q or "who is batting" in q or "batting team" in q:
        verified_fact = f"{batting_team} is currently batting against {bowling_team} in innings {innings.innings_number}."
        answer = verified_fact

    # 8. Target / runs required
    elif "target" in q or "runs required" in q or "need to win" in q:
        if innings.target is not None:
            needed = max(0, innings.target - innings.total_runs)
            balls_left = max(0, match.total_overs * 6 - innings.legal_balls)
            verified_fact = f"The target is {innings.target}. {batting_team} need {needed} more run(s) from {balls_left} ball(s)."
        else:
            verified_fact = f"No target has been set yet because {batting_team} are batting first (currently {innings.total_runs}/{innings.wickets})."
        answer = verified_fact

    # 9. Current score
    elif "current score" in q or "score" in q or "match status" in q:
        verified_fact = f"{batting_team} are {innings.total_runs}/{innings.wickets} in {innings.overs_display} overs (Run Rate: {innings.run_rate:.2f})."
        if innings.target is not None:
            verified_fact += f" Target: {innings.target}."
        answer = verified_fact

    # 10. Unsupported question — refuse cleanly without inventing facts
    if answer is None:
        return {
            "answer": (
                "I cannot answer that question from verified match data. "
                "Try asking about the current score, top scorer, striker's runs, current bowler, "
                "run rate, wickets, previous over, batting team, or target."
            ),
            "grounded": True,
            "source": "unsupported",
        }

    # Optional natural phrasing via Gemini while keeping numbers locked (deterministic is preferred)
    if is_ai_configured() and total_balls > 0:
        prompt = (
            "Rephrase this verified cricket fact in ONE short, natural sentence without changing "
            "ANY number, player name, or team name:\n\n"
            f"Fact: {verified_fact}"
        )
        phrased = generate_text(
            prompt,
            system_instruction="Never alter numbers or add unverified facts.",
            timeout=2.5,
        )
        if phrased:
            return {
                "answer": phrased.splitlines()[0].strip(),
                "grounded": True,
                "source": "gemini+database",
            }

    return {
        "answer": answer,
        "grounded": True,
        "source": "database",
    }
