from __future__ import annotations

import time
from collections import defaultdict, deque
from threading import Lock

from app.core.config import settings
from app.core.exceptions import RateLimitError

try:  # Redis is optional in development / tests
    import redis as redis_lib
except ImportError:  # pragma: no cover
    redis_lib = None


class RateLimiter:
    """Fixed-window rate limiter backed by Redis, with an in-process fallback."""

    def __init__(self) -> None:
        self._redis = None
        if redis_lib is not None:
            try:
                client = redis_lib.Redis.from_url(settings.redis_url, socket_connect_timeout=0.3)
                client.ping()
                self._redis = client
            except Exception:
                self._redis = None
        self._memory: dict[str, deque] = defaultdict(deque)
        self._lock = Lock()

    def check(self, key: str, limit: int, window_seconds: int = 60) -> None:
        if not settings.rate_limit_enabled:
            return
        now = time.time()
        if self._redis is not None:
            bucket = f"rl:{key}:{int(now // window_seconds)}"
            count = self._redis.incr(bucket)
            if count == 1:
                self._redis.expire(bucket, window_seconds)
            if count > limit:
                raise RateLimitError("Too many requests. Please retry shortly.")
            return
        with self._lock:
            entries = self._memory[key]
            while entries and entries[0] < now - window_seconds:
                entries.popleft()
            if len(entries) >= limit:
                raise RateLimitError("Too many requests. Please retry shortly.")
            entries.append(now)


rate_limiter = RateLimiter()
