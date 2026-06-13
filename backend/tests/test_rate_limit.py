from fastapi import HTTPException

from lablens_api.core.config import settings
from lablens_api.services.rate_limit import InMemoryRateLimiter


def test_in_memory_rate_limiter_allows_until_limit(monkeypatch) -> None:
    monkeypatch.setattr(settings, "rate_limit_enabled", True)
    limiter = InMemoryRateLimiter()

    limiter.check(key="test", limit=2, window_seconds=60)
    limiter.check(key="test", limit=2, window_seconds=60)

    try:
        limiter.check(key="test", limit=2, window_seconds=60)
    except HTTPException as exc:
        assert exc.status_code == 429
    else:
        raise AssertionError("Expected limiter to block the third request")


def test_in_memory_rate_limiter_can_be_disabled(monkeypatch) -> None:
    monkeypatch.setattr(settings, "rate_limit_enabled", False)
    limiter = InMemoryRateLimiter()

    for _ in range(5):
        limiter.check(key="test", limit=1, window_seconds=60)
