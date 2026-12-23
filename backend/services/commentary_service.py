"""Asynchronous AI Commentary (M6a) & Innings Summary (G2) service.

Strictly grounded in verified delivery/match facts — never invents stats or events.
"""
from sqlalchemy import func
from backend.extensions import db
from backend.models import Ball, Innings, Player, MatchEvent
from backend.services.ai_service import generate_text, is_ai_configured


def generate_ball_commentary(ball_id: int) -> dict | None:
    """Generate one grounded line of AI commentary for a persisted ball."""
    ball = db.session.get(Ball, ball_id)
    if not ball:
        return None

    striker = db.session.get(Player, ball.striker_id) if ball.striker_id else None
    bowler = db.session.get(Player, ball.bowler_id) if ball.bowler_id else None
    striker_name = striker.name if striker else "Batter"
    bowler_name = bowler.name if bowler else "Bowler"

    score_before = ball.score_after - ball.total_runs
    verified_facts = (
        f"Over {ball.over_number}.{ball.ball_number}, "
        f"Batter: {striker_name}, Bowler: {bowler_name}, "
        f"Runs on ball: {ball.total_runs} (bat: {ball.batter_runs}, extras: {ball.extra_runs} {ball.extras_type or 'none'}), "
        f"Wicket: {'YES (' + (ball.wicket_type or 'out') + ')' if ball.is_wicket else 'NO'}, "
        f"Score before: {score_before}/{ball.wickets_after - (1 if ball.is_wicket else 0)}, "
        f"Score after: {ball.score_after}/{ball.wickets_after}."
    )

    commentary_text = ball.commentary  # deterministic fallback already persisted
    source = "fallback"

    if is_ai_configured():
        prompt = (
            "Write EXACTLY ONE energetic, concise cricket commentary line (max 22 words) "
            "using ONLY the verified delivery facts below. Do NOT invent any other stats, "
            "milestones, player history, or events.\n\n"
            f"Facts: {verified_facts}"
        )
        ai_line = generate_text(
            prompt,
            system_instruction="You are a concise, factual cricket commentator.",
            timeout=3.0,
        )
        if ai_line:
            commentary_text = ai_line.splitlines()[0].strip()[:260]
            source = "gemini"

    ball.commentary = commentary_text
    db.session.commit()

    return {
        "type": "commentary",
        "matchId": ball.match_id,
        "seq": ball.seq,
        "over": ball.over_number,
        "ball": ball.ball_number,
        "commentary": commentary_text,
        "source": source,
    }


def generate_innings_summary(match_id: str, innings_number: int) -> dict | None:
    """Generate a verified 3-highlight innings summary (Bonus G2)."""
    innings = Innings.query.filter_by(match_id=match_id, innings_number=innings_number).first()
    if not innings:
        return None

    # Compute top batter from verified balls
    top_batter_row = (
        db.session.query(
            Player.name,
            func.sum(Ball.batter_runs).label("runs"),
            func.sum(db.case((Ball.extras_type.in_(["wide"]), 0), else_=1)).label("balls_faced"),
        )
        .join(Ball, Ball.striker_id == Player.id)
        .filter(Ball.innings_id == innings.id)
        .group_by(Player.id, Player.name)
        .order_by(func.sum(Ball.batter_runs).desc())
        .first()
    )

    # Compute best bowler from verified balls
    best_bowler_row = (
        db.session.query(
            Player.name,
            func.sum(db.case((Ball.is_wicket.is_(True), 1), else_=0)).label("wickets"),
            func.sum(
                db.case((Ball.extras_type.in_(["bye", "legbye"]), 0), else_=Ball.total_runs)
            ).label("runs_conceded"),
        )
        .join(Ball, Ball.bowler_id == Player.id)
        .filter(Ball.innings_id == innings.id)
        .group_by(Player.id, Player.name)
        .order_by(
            func.sum(db.case((Ball.is_wicket.is_(True), 1), else_=0)).desc(),
            func.sum(db.case((Ball.extras_type.in_(["bye", "legbye"]), 0), else_=Ball.total_runs)).asc(),
        )
        .first()
    )

    # Compute highest-scoring over from verified balls
    best_over_row = (
        db.session.query(
            Ball.over_number,
            func.sum(Ball.total_runs).label("over_runs"),
        )
        .filter(Ball.innings_id == innings.id)
        .group_by(Ball.over_number)
        .order_by(func.sum(Ball.total_runs).desc())
        .first()
    )

    batting_name = innings.batting_team.name if innings.batting_team else "Batting team"
    highlights = []
    if top_batter_row:
        highlights.append(
            f"Top scorer: {top_batter_row.name} scored {int(top_batter_row.runs)} runs ({int(top_batter_row.balls_faced)} balls)."
        )
    else:
        highlights.append(f"Team total: {batting_name} finished on {innings.total_runs}/{innings.wickets}.")

    if best_bowler_row:
        highlights.append(
            f"Best bowling: {best_bowler_row.name} took {int(best_bowler_row.wickets)} wicket(s) for {int(best_bowler_row.runs_conceded)} runs."
        )
    else:
        highlights.append(f"Wickets taken: {innings.wickets} wicket(s) fell in {innings.overs_display} overs.")

    if best_over_row:
        highlights.append(
            f"Biggest over: Over {best_over_row.over_number + 1} produced {int(best_over_row.over_runs)} runs."
        )
    else:
        highlights.append(f"Run rate: {batting_name} scored at {innings.run_rate:.2f} runs per over.")

    summary_text = (
        f"{batting_name} posted {innings.total_runs}/{innings.wickets} in {innings.overs_display} overs "
        f"(RR: {innings.run_rate:.2f})."
    )

    innings.summary_text = summary_text
    innings.summary_highlights = highlights[:3]
    db.session.commit()

    return {
        "type": "innings_summary",
        "matchId": match_id,
        "innings": innings_number,
        "summary": summary_text,
        "highlights": highlights[:3],
    }
