# Krikbuzz Live — Real-Time Cricket Match Centre with AI

A full-stack, real-time cricket platform built with **Flask**, **MySQL 8+**, **Redis**, **Flask-SocketIO**, **Google Gemini**, **Tailwind CSS**, and **Vanilla JavaScript**.

## Features

- **M1 — Authentication & RBAC**: Bcrypt password hashing, signed JWT tokens, public signup hardcoded to `role="fan"`, admin-only endpoints protected server-side.
- **M2 — Accurate Cricket Scoring Engine**: Dot, single, double, triple, four, six, wide, no-ball, bye, leg bye, and all dismissal types (`bowled`, `caught`, `runout`, `lbw`, `stumped`). Exact legal-ball run rate formula `(Total Runs × 6) / Legal Balls`.
- **M3 — Lossless Real-Time Delivery & Replay**: Flask-SocketIO mounted at `/ws?matchId=demo&since=<seq>`. Every ball is persisted to MySQL with an increasing sequence number before broadcast. Reconnect algorithm buffers live events while replaying missed DB deliveries to prevent drops or duplicates.
- **M4 — Over Predictions & Leaderboard**: Predict `0-5`, `6-10`, or `11+` runs for the next over. Locks as soon as the over starts, rejects duplicates, scores transactionally (+10 exact, +3 adjacent index, 0 miss), and updates the leaderboard.
- **M5 — Fan Chat & AI Moderation**: Redis-backed sliding-window rate limit (5 messages / 10 seconds per user across instances). Gemini moderation with conservative fallback returning **HTTP 422** for abusive content (never broadcast).
- **M6(a) — Async AI Commentary**: Live balls broadcast immediately; commentary jobs are pushed to Redis queue for background Gemini generation with grounded deterministic fallback.
- **M6(b) — Grounded Ask the Match AI**: All numeric statistics computed from MySQL first; deterministic templates prevent hallucinations; unsupported questions are refused cleanly.
- **M7 — Accessible, Responsive UI**: Mobile-first dark sports dashboard with semantic HTML, keyboard focus states, loading/error states, toast notifications, and reconnection indicators.
- **Bonus G1 — Redis Scaling**: Redis Socket.IO message queue, distributed simulator locking, cross-instance rate limiting, and a 50-client load-test script.
- **Bonus G2 — Innings Summary**: Automatically computes 3 verified highlights at innings end.

## Tech Stack

- **Frontend**: HTML5, CSS3, Vanilla JS, Tailwind CSS, Bootstrap Icons, Socket.IO JS Client
- **Backend**: Python 3, Flask, Blueprints, Flask-SocketIO, Flask-CORS, Flask-JWT-Extended, Flask-Bcrypt
- **Database**: MySQL 8+, SQLAlchemy ORM, Flask-Migrate (Alembic)
- **Coordination & Queues**: Redis 7+
- **AI**: Google Gemini API (`google-genai`)
- **Deployment**: Docker Compose, Render (`render.yaml`), `Procfile`

## Folder Structure

```
krikbuzz-live/
├── backend/
│   ├── app.py                  # Flask application factory & Socket.IO /ws setup
│   ├── config.py               # Environment configs (dev/prod/test)
│   ├── extensions.py           # SQLAlchemy, Migrate, JWT, Bcrypt, SocketIO
│   ├── seed.py                 # Idempotent demo match + admin seed script
│   ├── models/                 # User, Team, Player, Match, Innings, Ball, Prediction, Chat, Event
│   ├── routes/                 # Auth, Match, Prediction, Leaderboard, Chat, AI, Admin Blueprints
│   ├── services/               # Cricket engine, Scoring, Simulator, Redis, Moderation, AI Q&A
│   ├── sockets/                # Match replay/live Socket.IO handlers & chat broadcast
│   ├── workers/                # Independent simulator_worker.py & ai_worker.py
│   ├── scripts/load_test_ws.py # 50-client Socket.IO load test script
│   └── tests/                  # Automated pytest suite
├── frontend/
│   ├── index.html              # Landing page with live preview
│   ├── login.html / signup.html
│   ├── dashboard.html          # Full live match centre
│   ├── profile.html            # Fan profile & prediction history
│   ├── admin.html              # Protected admin simulator control
│   ├── css/                    # style.css & responsive.css
│   └── js/                     # config, api, auth, socket, scoreboard, commentary, predictions, leaderboard, chat, ask-match, dashboard, admin, profile
├── requirements.txt
├── .env.example
├── Dockerfile
├── docker-compose.yml
├── Procfile
├── render.yaml
├── README.md
└── ARCHITECTURE.md
```

## Quick Start (Docker Compose — Recommended)

```bash
cp .env.example .env
# Edit .env with your secrets and GEMINI_API_KEY
docker compose up --build
```

Services started:
- `mysql` on port `3306`
- `redis` on port `6379`
- `api` (Flask + Socket.IO) on `http://localhost:5000`
- `simulator` (continuous `demo` match worker)
- `ai_worker` (async commentary worker)

## Manual Local Setup

### 1. Install Dependencies
```bash
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# Linux/macOS:
source .venv/bin/activate

pip install -r requirements.txt
```

### 2. Configure Environment Variables
```bash
cp .env.example .env
```
Set `DATABASE_URL` (MySQL 8+), `REDIS_URL`, `SECRET_KEY`, `JWT_SECRET_KEY`, `ADMIN_EMAIL`, `ADMIN_PASSWORD`, and `GEMINI_API_KEY`.

### 3. MySQL Setup & Migrations
```sql
CREATE DATABASE krikbuzz_live CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'krikbuzz'@'localhost' IDENTIFIED BY 'krikbuzz_password';
GRANT ALL PRIVILEGES ON krikbuzz_live.* TO 'krikbuzz'@'localhost';
FLUSH PRIVILEGES;
```
Initialize & seed:
```bash
python -m backend.seed
```
For Alembic migrations:
```bash
flask --app backend/app.py db init
flask --app backend/app.py db migrate -m "initial schema"
flask --app backend/app.py db upgrade
```

### 4. Start Services (3 terminals)
```bash
# Terminal 1 — API & Socket.IO server
python -m backend.app

# Terminal 2 — Independent continuous simulator worker (demo match)
python -m backend.workers.simulator_worker

# Terminal 3 — Async AI commentary worker
python -m backend.workers.ai_worker
```

## Running Automated Tests

```bash
pytest -v backend/tests
```

## WebSocket Load Test (50 Concurrent Clients)

```bash
python backend/scripts/load_test_ws.py --url http://127.0.0.1:5000 --match demo --clients 50 --duration 15
```

## API Contract

| Method | Endpoint | Auth | Purpose |
|---|---|---|---|
| GET | `/api/health` | Public | Health check `{"status": "ok"}` |
| POST | `/api/auth/signup` | Public | Create fan account (always `role: "fan"`) |
| POST | `/api/auth/login` | Public | Issue JWT token |
| GET | `/api/auth/me` | JWT | Current user profile |
| GET | `/api/matches` | Public | List matches & live scoreboards |
| GET | `/api/matches/:id` | Public | Match details & scoreboard |
| GET | `/api/matches/:id/balls?since=<seq>` | Public | Replay balls after `seq` |
| WS | `/ws?matchId=<id>&since=<seq>` | Public | Socket.IO live stream + lossless replay |
| POST | `/api/matches/:id/predictions` | JWT | Submit over prediction (`0-5`, `6-10`, `11+`) |
| GET | `/api/matches/:id/leaderboard` | Public | Ranked prediction leaderboard |
| POST | `/api/matches/:id/chat` | JWT | Moderated fan chat (5 msgs/10s, 422 on abuse) |
| POST | `/api/matches/:id/ask` | Public | Grounded Ask the Match AI |
| POST | `/api/matches/:id/simulate` | Admin | Trigger simulated delivery |
| GET | `/api/admin/status` | Admin | Simulator & match event status |
| POST | `/api/admin/simulator/:id/toggle` | Admin | Pause/resume simulator |

> **Socket.IO Protocol Note**: Flask-SocketIO uses the Socket.IO v4 protocol mounted at `path="/ws"`. Connect with `io(url, { path: "/ws", query: { matchId: "demo", since: 0 } })`.
