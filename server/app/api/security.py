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


def client_key(request: Request, proxy_hops: int = 0) -> str:
    """Who is asking. Behind `proxy_hops` trusted proxies the real address is the one the
    nearest proxy appended, i.e. counted from the right of X-Forwarded-For (anything further
    left is client-supplied and could be forged)."""
    if proxy_hops > 0:
        parts = [
            p.strip() for p in request.headers.get("x-forwarded-for", "").split(",") if p.strip()
        ]
        if len(parts) >= proxy_hops:
            return parts[-proxy_hops]
    return request.client.host if request.client else "unknown"


class RunGate:
    """Caps how many agent runs execute at once, so a burst cannot pile up spend.

    A slot expires after `ttl_s` even if never released, so a dropped connection can never
    lock the service."""

    def __init__(self, limit: int, ttl_s: float = 300.0) -> None:
        self._limit, self._ttl = limit, ttl_s
        self._slots: list[float] = []

    def acquire(self) -> None:
        now = time.monotonic()
        self._slots = [t for t in self._slots if now - t < self._ttl]
        if len(self._slots) >= self._limit:
            raise HTTPException(
                status_code=429, detail="The agent is busy with other runs. Try again shortly."
            )
        self._slots.append(now)

    def release(self) -> None:
        if self._slots:
            self._slots.pop(0)
