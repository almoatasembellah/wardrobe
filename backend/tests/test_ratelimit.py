"""Per-client limits and the global cap on simultaneous photo embeddings."""

import threading

import pytest
from fastapi import HTTPException

from app.core.ratelimit import Concurrency, RateLimiter


def test_sliding_window_limit_per_client() -> None:
    limiter = RateLimiter(limit=3, window=60)
    assert [limiter.allow("a") for _ in range(4)] == [True, True, True, False]
    assert limiter.allow("b")  # another client has its own budget
    limiter.reset()
    assert limiter.allow("a")


def test_concurrency_cap_refuses_when_full(monkeypatch) -> None:
    cap = Concurrency(1)
    started, release = threading.Event(), threading.Event()

    def hold() -> None:
        with cap.slot():
            started.set()
            release.wait(5)

    t = threading.Thread(target=hold)
    t.start()
    started.wait(5)
    monkeypatch.setattr(cap._sem, "acquire", lambda timeout: False)  # don't wait 10 s in tests
    with pytest.raises(HTTPException) as exc, cap.slot():
        pass
    assert exc.value.status_code == 503
    release.set()
    t.join()
