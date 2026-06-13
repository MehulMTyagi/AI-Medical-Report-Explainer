import time
from dataclasses import dataclass
from threading import Lock

from fastapi import HTTPException, Request, status

from lablens_api.core.config import settings


@dataclass
class RateBucket:
    reset_at: float
    count: int = 0


class InMemoryRateLimiter:
    def __init__(self) -> None:
        self._buckets: dict[str, RateBucket] = {}
        self._lock = Lock()

    def check(self, *, key: str, limit: int, window_seconds: int) -> None:
        if not settings.rate_limit_enabled:
            return

        now = time.monotonic()
        with self._lock:
            bucket = self._buckets.get(key)
            if bucket is None or bucket.reset_at <= now:
                self._buckets[key] = RateBucket(reset_at=now + window_seconds, count=1)
                return

            if bucket.count >= limit:
                retry_after = max(1, int(bucket.reset_at - now))
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Too many requests. Please try again later.",
                    headers={"Retry-After": str(retry_after)},
                )

            bucket.count += 1

    def reset(self) -> None:
        with self._lock:
            self._buckets.clear()


rate_limiter = InMemoryRateLimiter()


def get_client_ip(request: Request) -> str:
    forwarded_for = request.headers.get("x-forwarded-for")
    if forwarded_for:
        return forwarded_for.split(",", 1)[0].strip()
    return request.client.host if request.client else "unknown"


def check_login_rate_limit(request: Request, email: str) -> None:
    ip_address = get_client_ip(request)
    normalized_email = email.strip().lower()
    rate_limiter.check(
        key=f"login:{ip_address}:{normalized_email}",
        limit=settings.login_rate_limit,
        window_seconds=settings.login_rate_limit_window_seconds,
    )


def check_upload_rate_limit(request: Request, user_id: str) -> None:
    ip_address = get_client_ip(request)
    rate_limiter.check(
        key=f"upload:{user_id}:{ip_address}",
        limit=settings.upload_rate_limit,
        window_seconds=settings.upload_rate_limit_window_seconds,
    )
