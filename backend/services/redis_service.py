"""Redis helper with safe in-memory fallback for local dev/testing.

In production, configure REDIS_URL to enable cross-instance:
- Socket.IO message queue
- Sliding-window chat rate limiting (5 msgs / 10s per user)
- Distributed simulator lock (TTL + owner verification)
- Asynchronous AI commentary job queue
"""
import json
import threading
import time
import logging
from collections import defaultdict, deque

logger = logging.getLogger(__name__)

_redis_client = None
_redis_initialized = False
_redis_lock = threading.Lock()

# In-memory fallbacks (used ONLY when Redis is unavailable)
_rate_buckets: dict[str, deque] = defaultdict(deque)
_rate_lock = threading.Lock()
_mem_locks: dict[str, tuple[str, float]] = {}
_mem_lock_guard = threading.Lock()
_mem_ai_queue: deque = deque()
_mem_ai_seen: set[str] = set()
_mem_ai_lock = threading.Lock()


def get_redis_client(redis_url: str | None = None):
    """Return a connected Redis client, or None if unreachable."""
    global _redis_client, _redis_initialized
    if _redis_initialized:
        return _redis_client
    with _redis_lock:
        if _redis_initialized:
            return _redis_client
        url = redis_url
        if not url:
            try:
                from flask import current_app
                url = current_app.config.get("REDIS_URL")
            except RuntimeError:
                url = None
        if url:
            try:
                import redis
                client = redis.from_url(url, socket_connect_timeout=1.5, socket_timeout=1.5, decode_responses=True)
                client.ping()
                _redis_client = client
                logger.info("Connected to Redis at %s", url)
            except Exception as exc:
                logger.warning("Redis unavailable (%s); using in-memory fallback.", exc)
                _redis_client = None
        _redis_initialized = True
        return _redis_client


def reset_redis_state():
    """Clear in-memory fallback state (used in tests)."""
    with _rate_lock:
        _rate_buckets.clear()
    with _mem_lock_guard:
        _mem_locks.clear()
    with _mem_ai_lock:
        _mem_ai_queue.clear()
        _mem_ai_seen.clear()


def check_rate_limit(key: str, max_requests: int = 5, window_seconds: int = 10) -> tuple[bool, int]:
    """Sliding-window rate limiter.

    Returns (allowed: bool, remaining: int).
    Uses Redis sorted sets when available for cross-instance accuracy.
    """
    client = get_redis_client()
    now = time.time()
    cutoff = now - window_seconds

    if client is not None:
        try:
            pipe = client.pipeline()
            member = f"{now:.6f}-{time.monotonic_ns()}"
            pipe.zremrangebyscore(key, 0, cutoff)
            pipe.zcard(key)
            pipe.execute()
            current_count = int(client.zcard(key))
            if current_count >= max_requests:
                return False, 0
            pipe = client.pipeline()
            pipe.zadd(key, {member: now})
            pipe.expire(key, window_seconds + 2)
            pipe.execute()
            return True, max(0, max_requests - (current_count + 1))
        except Exception as exc:
            logger.warning("Redis rate limit error (%s); falling back to memory.", exc)

    with _rate_lock:
        dq = _rate_buckets[key]
        while dq and dq[0] <= cutoff:
            dq.popleft()
        if len(dq) >= max_requests:
            return False, 0
        dq.append(now)
        return True, max(0, max_requests - len(dq))


def acquire_distributed_lock(lock_key: str, owner_id: str, ttl_seconds: int = 15) -> bool:
    """Acquire a distributed lock with expiration and owner tracking."""
    client = get_redis_client()
    if client is not None:
        try:
            acquired = client.set(lock_key, owner_id, nx=True, ex=ttl_seconds)
            if acquired:
                return True
            current_owner = client.get(lock_key)
            if current_owner == owner_id:
                client.expire(lock_key, ttl_seconds)
                return True
            return False
        except Exception as exc:
            logger.warning("Redis lock error (%s); using in-memory lock.", exc)

    now = time.time()
    with _mem_lock_guard:
        existing = _mem_locks.get(lock_key)
        if existing is None or existing[1] <= now or existing[0] == owner_id:
            _mem_locks[lock_key] = (owner_id, now + ttl_seconds)
            return True
        return False


def release_distributed_lock(lock_key: str, owner_id: str) -> None:
    """Release lock only if owned by owner_id."""
    client = get_redis_client()
    if client is not None:
        try:
            lua = """
            if redis.call("get", KEYS[1]) == ARGV[1] then
                return redis.call("del", KEYS[1])
            else
                return 0
            end
            """
            client.eval(lua, 1, lock_key, owner_id)
            return
        except Exception:
            pass

    with _mem_lock_guard:
        existing = _mem_locks.get(lock_key)
        if existing and existing[0] == owner_id:
            del _mem_locks[lock_key]


def enqueue_ai_job(job: dict, dedup_key: str | None = None) -> bool:
    """Push an AI commentary/summary job onto Redis list (or memory fallback)."""
    client = get_redis_client()
    if client is not None:
        try:
            if dedup_key:
                added = client.set(f"ai:dedup:{dedup_key}", "1", nx=True, ex=3600)
                if not added:
                    return False
            client.rpush("ai:jobs", json.dumps(job))
            return True
        except Exception as exc:
            logger.warning("Redis AI queue error (%s); using memory queue.", exc)

    with _mem_ai_lock:
        if dedup_key:
            if dedup_key in _mem_ai_seen:
                return False
            _mem_ai_seen.add(dedup_key)
        _mem_ai_queue.append(job)
        return True


def dequeue_ai_job(timeout: int = 1) -> dict | None:
    """Pop an AI job from Redis list (or memory fallback)."""
    client = get_redis_client()
    if client is not None:
        try:
            result = client.blpop("ai:jobs", timeout=timeout)
            if result:
                return json.loads(result[1])
            return None
        except Exception:
            pass

    with _mem_ai_lock:
        if _mem_ai_queue:
            return _mem_ai_queue.popleft()
    return None
