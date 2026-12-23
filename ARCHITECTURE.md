# Krikbuzz Live — Architecture Overview

## System Architecture

```mermaid
flowchart LR
    subgraph Clients["Frontend Clients (HTML / Tailwind / Vanilla JS)"]
        UI["Live Match Centre\n(Socket.IO Client)"]
        AdminUI["Admin Control Panel"]
    end

    subgraph WebTier["Flask API & Socket.IO Tier"]
        API1["Flask + Socket.IO Instance 1\n(/ws & /api/*)"]
        API2["Flask + Socket.IO Instance N\n(/ws & /api/*)"]
    end

    subgraph Workers["Independent Background Workers"]
        SIM["simulator_worker.py\n(Single-owner lock)"]
        AIW["ai_worker.py\n(Async commentary)"]
    end

    subgraph DataTier["Shared State & Messaging"]
        MYSQL[("MySQL 8+\nMatches, Balls, Predictions,\nChat, Users, Events")]
        REDIS[("Redis 7+\nSocket.IO MQ, Rate Limit,\nDistributed Lock, AI Queue")]
    end

    GEMINI["Google Gemini API"]

    UI <-->|REST + Socket.IO /ws| API1
    UI <-->|REST + Socket.IO /ws| API2
    AdminUI -->|JWT Admin REST| API1

    API1 <--> MYSQL
    API2 <--> MYSQL
    API1 <--> REDIS
    API2 <--> REDIS

    SIM -->|Persist Ball + seq| MYSQL
    SIM -->|Lock & Publish| REDIS
    SIM -->|Enqueue AI Job| REDIS

    AIW -->|Dequeue Job| REDIS
    AIW -->|Read Facts / Save Commentary| MYSQL
    AIW -->|Short-timeout Call| GEMINI
    AIW -->|Broadcast Commentary| REDIS

    API1 -->|Moderation / Q&A| GEMINI
    API2 -->|Moderation / Q&A| GEMINI
```

## Key Engineering Designs

### 1. Monotonic Ball Sequence Generation
Every delivery persisted in the `balls` table receives a unique, strictly increasing `seq` per match enforced by `UNIQUE(match_id, seq)`. All writes persist to MySQL **before** emitting to Socket.IO.

### 2. Lossless Reconnect & Replay Algorithm
Naive replay (`SELECT * FROM balls WHERE seq > since` followed by `join_room`) has a race window where live deliveries arriving between the query and room join are lost.

Our `backend/sockets/match_socket.py` prevents this:
1. Join the Socket.IO room `match:<id>` **first**.
2. Register the connection's `sid` in `_replaying_sids` so live broadcasts are buffered for that client.
3. Capture the DB high-water mark (`MAX(seq)`).
4. Fetch and emit historical deliveries where `since < seq <= high_water` in ascending order.
5. Flush buffered live events where `seq > high_water`, deduplicating by `seq`.
6. Remove `sid` from `_replaying_sids` and continue normal live delivery.

On the client side (`frontend/js/socket.js`), `lastSeq` is persisted in `localStorage` and every incoming ball is deduplicated against a `Set` of seen sequence numbers.

### 3. Single-Owner Continuous Demo Simulator
`backend/workers/simulator_worker.py` runs as a separate process from the Flask web server. Before generating a ball, it acquires both:
- A Redis lock (`SET sim:lock:<match_id> <owner_id> NX EX <ttl>`) with atomic Lua release.
- A DB lease on `simulator_states` (`owner_id` + `lock_expires_at`).

This prevents duplicate balls even if multiple worker containers are deployed or restarted.

### 4. Prediction Locking & Scoring
- Unique constraint `UNIQUE(user_id, match_id, innings_number, over_number)` prevents duplicates even under concurrent submissions.
- Predictions lock as soon as the target over starts (any ball bowled or `legal_balls >= over * 6`).
- Scoring compares bucket **indices** (`0-5` → 0, `6-10` → 1, `11+` → 2):
  - `|pred - actual| == 0` → **10 pts**
  - `|pred - actual| == 1` → **3 pts**
  - `|pred - actual| >= 2` → **0 pts**

### 5. Chat Moderation & Cross-Instance Rate Limiting
- Redis sorted-set sliding window enforces **5 messages / 10 seconds per user** across all Flask instances.
- Messages pass a fast local abuse filter and Gemini moderation (short timeout).
- Abusive messages return **HTTP 422** and are never persisted or broadcast.
- If Gemini is unavailable, `MODERATION_FALLBACK_POLICY=strict` blocks profane/spam patterns (or `block_all` pauses chat entirely). It never silently allows all content.

### 6. Grounded Ask the Match AI (Anti-Hallucination)
1. Query MySQL for verified match rows (`matches`, `innings`, `balls`, `players`).
2. Calculate every numeric metric (total runs, wickets, run rate, striker runs, top scorer, previous over) in Python/SQL.
3. Build a verified fact string and prefer deterministic templates for simple stat queries.
4. Refuse unsupported/off-topic questions explicitly rather than guessing.

### 7. Scaling Toward 100,000 Concurrent Fans
This repository implements the foundational multi-instance architecture (Redis Socket.IO message queue, stateless JWT auth, DB-persisted event log, separate simulator & AI workers). To serve 100,000 concurrent fans in production, additional infrastructure would be needed:
- **Horizontal WebSocket tier**: Multiple Flask-SocketIO pods behind an L4/L7 load balancer with sticky sessions (for polling fallback) and Redis Cluster pub/sub.
- **Connection fan-out bottleneck**: Python eventlet processes typically sustain a few thousand concurrent sockets each; beyond that, a dedicated fan-out edge (e.g. Redis Streams + Go/Node edge gateway or managed WebSocket service) reduces GIL/memory pressure.
- **Database read pressure**: Serve historical `/balls?since=` replay from read replicas or Redis sorted sets instead of hitting the primary MySQL writer.
- **CDN & caching**: Cache static frontend assets and `/api/matches/:id/leaderboard` responses with short TTLs.

*(Note: The included `backend/scripts/load_test_ws.py` targets 50 concurrent clients locally; 100,000-user load testing has not been performed.)*
