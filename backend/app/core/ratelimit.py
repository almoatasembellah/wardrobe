"""Small in-process limits for public endpoints.

The client address is `request.client.host`, which uvicorn fills from X-Forwarded-For only
when the request comes from a trusted proxy (127.0.0.1 by default). In production the edge
proxy (nginx) MUST overwrite X-Forwarded-For with the real client address, otherwise a
visitor could send their own header and look like a new client on every request.

Limits live in this process's memory: with several API processes, move them to Redis.
"""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque
from contextlib import contextmanager

from fastapi import HTTPException, Request


def client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


class RateLimiter:
    """At most `limit` hits per `window` seconds per key (sliding window)."""

    def __init__(self, limit: int, window: float) -> None:
        self.limit = limit
        self.window = window
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(self, key: str) -> bool:
        now = time.monotonic()
        with self._lock:
            hits = self._hits[key]
            while hits and now - hits[0] > self.window:
                hits.popleft()
            if len(hits) >= self.limit:
                return False
            hits.append(now)
            if len(self._hits) > 50_000:  # forget idle clients so memory stays bounded
                for k in [k for k, v in self._hits.items() if not v][:10_000]:
                    del self._hits[k]
            return True

    def check(
        self, request: Request, message: str = "Too many requests. Please wait a minute."
    ) -> None:
        if not self.allow(client_ip(request)):
            raise HTTPException(429, message)

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


class Concurrency:
    """A cap on how many heavy jobs (e.g. photo embeddings) run at once, whoever sends them:
    a spoofed address can dodge a per-client limit, but not this one."""

    def __init__(self, slots: int) -> None:
        self._sem = threading.BoundedSemaphore(slots)

    @contextmanager
    def slot(self, message: str = "Busy right now. Please try again in a few seconds."):
        if not self._sem.acquire(timeout=10):
            raise HTTPException(503, message)
        try:
            yield
        finally:
            self._sem.release()
