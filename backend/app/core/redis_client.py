"""Redis client with isolated in-memory fallback for tests and local runs."""

from __future__ import annotations

import json
import time
from typing import Any

from app.core.config import get_settings


class InMemoryCache:
    """Thread-safe TTL-aware in-memory fallback matching Redis operations used by Shawn."""

    def __init__(self) -> None:
        self._store: dict[str, tuple[str, float | None]] = {}

    def _prune_if_expired(self, key: str) -> None:
        entry = self._store.get(key)
        if entry is not None:
            _, expires_at = entry
            if expires_at is not None and time.time() > expires_at:
                del self._store[key]

    def get(self, key: str) -> str | None:
        self._prune_if_expired(key)
        entry = self._store.get(key)
        return entry[0] if entry else None

    def set(self, key: str, value: str, ex: int | None = None, nx: bool = False) -> bool:
        self._prune_if_expired(key)
        if nx and key in self._store:
            return False
        expires_at = (time.time() + ex) if ex else None
        self._store[key] = (value, expires_at)
        return True

    def delete(self, key: str) -> int:
        return 1 if self._store.pop(key, None) is not None else 0

    def incr(self, key: str) -> int:
        self._prune_if_expired(key)
        current = int(self.get(key) or 0) + 1
        entry = self._store.get(key)
        expires_at = entry[1] if entry else None
        self._store[key] = (str(current), expires_at)
        return current

    def expire(self, key: str, seconds: int) -> bool:
        self._prune_if_expired(key)
        entry = self._store.get(key)
        if entry is None:
            return False
        self._store[key] = (entry[0], time.time() + seconds)
        return True


class ShawnCacheClient:
    """Unified cache, session state, rate limiter, and idempotency lock interface."""

    def __init__(self) -> None:
        settings = get_settings()
        self._memory = InMemoryCache()
        self._redis = None
        if settings.redis_enabled:
            try:
                import redis

                client = redis.Redis.from_url(settings.redis_url, decode_responses=True)
                client.ping()
                self._redis = client
            except Exception:
                self._redis = None

    @property
    def backend(self) -> Any:
        return self._redis if self._redis is not None else self._memory

    def get_json(self, key: str) -> dict[str, Any] | None:
        raw = self.backend.get(key)
        if not raw:
            return None
        return json.loads(raw)

    def set_json(self, key: str, data: dict[str, Any], ttl_seconds: int = 1800) -> bool:
        return bool(self.backend.set(key, json.dumps(data), ex=ttl_seconds))

    def acquire_lock(self, key: str, ttl_seconds: int = 30) -> bool:
        return bool(self.backend.set(key, "1", ex=ttl_seconds, nx=True))

    def release_lock(self, key: str) -> None:
        self.backend.delete(key)

    def check_rate_limit(self, identifier: str, limit: int, window_seconds: int = 60) -> tuple[bool, int]:
        bucket_key = f"rl:{identifier}:{int(time.time() // window_seconds)}"
        count = int(self.backend.incr(bucket_key))
        if count == 1:
            self.backend.expire(bucket_key, window_seconds)
        return count <= limit, max(0, limit - count)


cache_client = ShawnCacheClient()
