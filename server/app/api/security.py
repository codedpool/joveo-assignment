"""Passcode guard and a small per-client rate limit (protects the API and OpenAI/Adzuna budgets)."""

from __future__ import annotations

import hmac
import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request

from app.core.config import Settings


class RateLimiter:
    """Sliding window: at most `limit` hits per `window_s` seconds per key."""

    def __init__(self, limit: int, window_s: float = 60.0) -> None:
        self._limit, self._window = limit, window_s
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def check(self, key: str) -> None:
        now = time.monotonic()
        q = self._hits[key]
        while q and now - q[0] > self._window:
            q.popleft()
        if len(q) >= self._limit:
            raise HTTPException(status_code=429, detail="Too many requests, slow down.")
        q.append(now)


def check_passcode(request: Request, settings: Settings) -> None:
    """No-op unless DEMO_PASSCODE is configured."""
    if not settings.demo_passcode:
        return
    supplied = request.headers.get("x-demo-passcode", "")
    if not hmac.compare_digest(supplied.encode(), settings.demo_passcode.encode()):
        raise HTTPException(status_code=401, detail="A valid demo passcode is required.")
