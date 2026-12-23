"""Idempotent database seed script for Krikbuzz Live.

Creates:
- Admin user (from ADMIN_EMAIL / ADMIN_PASSWORD env vars — NEVER public signup)
- Sample teams: India Titans (IND) & Australia Strikers (AUS)
- 11 realistic players per team
- Live demo match with ID 'demo'
- Initial Innings 1 and SimulatorState
"""
import os
from backend.app import create_app
from backend.extensions import db
from backend.models import User, Team, Player, Match, Innings, SimulatorState
from backend.services.auth_service import hash_password

IND_PLAYERS = [
    ("Rohit Verma", "batter"),
    ("Shubman Gill", "batter"),
    ("Virat Sharma", "batter"),
    ("Surya Kumar", "batter"),
    ("Rishabh Pant", "wk"),
    ("Hardik Patel", "allrounder"),
    ("Ravindra Jadeja", "allrounder"),
    ("Kuldeep Yadav", "bowler"),
    ("Jasprit Bumrah", "bowler"),
    ("Mohammed Shami", "bowler"),
    ("Arshdeep Singh", "bowler"),
]

AUS_PLAYERS = [
    ("Travis Head", "batter"),
    ("David Warner", "batter"),
    ("Mitch Marsh", "allrounder"),
    ("Steve Smith", "batter"),
    ("Glenn Maxwell", "allrounder"),
    ("Josh Inglis", "wk"),
    ("Marcus Stoinis", "allrounder"),
    ("Pat Cummins", "bowler"),
    ("Mitchell Starc", "bowler"),
    ("Adam Zampa", "bowler"),
    ("Josh Hazlewood", "bowler"),
]


def _ensure_mysql_database_exists() -> None:
    """Create the MySQL database automatically if it does not exist yet."""
    from flask import current_app
    from sqlalchemy.engine import make_url
    import pymysql

    uri = current_app.config.get("SQLALCHEMY_DATABASE_URI", "")
    if not uri.startswith("mysql"):
        return
    url = make_url(uri)
    db_name = url.database
    if not db_name:
        return
    conn = pymysql.connect(
        host=url.host or "localhost",
        port=url.port or 3306,
        user=url.username,
        password=url.password or "",
        charset="utf8mb4",
    )
    try:
        with conn.cursor() as cur:
            cur.execute(
                f"CREATE DATABASE IF NOT EXISTS `{db_name}` "
                "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
            )
        conn.commit()
    finally:
        conn.close()


def seed_database() -> None:
    _ensure_mysql_database_exists()
    db.create_all()

    # 1. Seed Admin User securely
    admin_email = os.getenv("ADMIN_EMAIL", "admin@krikbuzz.live").strip().lower()
    admin_name = os.getenv("ADMIN_NAME", "Krikbuzz Admin").strip()
    admin_password = os.getenv("ADMIN_PASSWORD", "Admin@StrongPassword123!")
    if not User.query.filter_by(email=admin_email).first():
        admin = User(
            name=admin_name,
            email=admin_email,
            password_hash=hash_password(admin_password),
            role="admin",
        )
        db.session.add(admin)
        db.session.flush()

    # 2. Seed Teams
    ind = Team.query.filter_by(short_name="IND").first()
    if not ind:
        ind = Team(name="India Titans", short_name="IND", logo="IN")
        db.session.add(ind)
        db.session.flush()

    aus = Team.query.filter_by(short_name="AUS").first()
    if not aus:
        aus = Team(name="Australia Strikers", short_name="AUS", logo="AU")
        db.session.add(aus)
        db.session.flush()

    # 3. Seed Players
    if Player.query.filter_by(team_id=ind.id).count() == 0:
        for name, role in IND_PLAYERS:
            db.session.add(Player(team_id=ind.id, name=name, role=role))
        db.session.flush()

    if Player.query.filter_by(team_id=aus.id).count() == 0:
        for name, role in AUS_PLAYERS:
            db.session.add(Player(team_id=aus.id, name=name, role=role))
        db.session.flush()

    # 4. Seed Demo Match (ID: "demo")
    demo = db.session.get(Match, "demo")
    if not demo:
        demo = Match(
            id="demo",
            name="India Titans vs Australia Strikers — Live T20",
            venue="Wankhede Stadium, Mumbai",
            format="T20",
            total_overs=20,
            status="live",
            current_innings=1,
            team_a_id=ind.id,
            team_b_id=aus.id,
        )
        db.session.add(demo)
        db.session.flush()

    # 5. Seed Innings 1
    inn1 = Innings.query.filter_by(match_id="demo", innings_number=1).first()
    if not inn1:
        ind_players = Player.query.filter_by(team_id=ind.id).order_by(Player.id.asc()).all()
        aus_bowlers = (
            Player.query.filter_by(team_id=aus.id)
            .filter(Player.role.in_(["bowler", "allrounder"]))
            .order_by(Player.id.asc())
            .all()
        )
        inn1 = Innings(
            match_id="demo",
            innings_number=1,
            batting_team_id=ind.id,
            bowling_team_id=aus.id,
            total_runs=0,
            wickets=0,
            legal_balls=0,
            status="in_progress",
            striker_id=ind_players[0].id if ind_players else None,
            non_striker_id=ind_players[1].id if len(ind_players) > 1 else None,
            bowler_id=aus_bowlers[0].id if aus_bowlers else None,
            next_batter_index=2,
        )
        db.session.add(inn1)

    # 6. Seed SimulatorState
    sim = SimulatorState.query.filter_by(match_id="demo").first()
    if not sim:
        sim = SimulatorState(match_id="demo", is_running=True, current_seq=0)
        db.session.add(sim)

    db.session.commit()
    print("Seed complete: demo match, teams, players, and admin user are ready.")


if __name__ == "__main__":
    app = create_app()
    with app.app_context():
        seed_database()
