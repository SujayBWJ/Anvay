import math
import threading
import time
from dataclasses import dataclass
from hashlib import sha256

from fastapi import Request

from app.errors import AppError


@dataclass
class _Bucket:
    tokens: float
    updated_at: float
    last_seen: float


class TokenBucketLimiter:
    def __init__(self) -> None:
        self._buckets: dict[tuple[str, str, str], _Bucket] = {}
        self._lock = threading.Lock()
        self._next_cleanup = 0.0

    def consume(
        self,
        key: tuple[str, str, str],
        capacity: int,
        period_seconds: float,
        *,
        now: float | None = None,
    ) -> int | None:
        if capacity < 1 or period_seconds <= 0:
            raise ValueError("The token bucket capacity and period must be positive.")

        current_time = time.monotonic() if now is None else now
        refill_rate = capacity / period_seconds
        with self._lock:
            if current_time >= self._next_cleanup:
                stale_before = current_time - max(period_seconds * 2, 300)
                self._buckets = {
                    bucket_key: bucket
                    for bucket_key, bucket in self._buckets.items()
                    if bucket.last_seen >= stale_before
                }
                self._next_cleanup = current_time + 60

            bucket = self._buckets.get(key)
            if bucket is None:
                bucket = _Bucket(float(capacity), current_time, current_time)
                self._buckets[key] = bucket
            else:
                elapsed = max(current_time - bucket.updated_at, 0)
                bucket.tokens = min(capacity, bucket.tokens + elapsed * refill_rate)
                bucket.updated_at = current_time
                bucket.last_seen = current_time

            if bucket.tokens >= 1:
                bucket.tokens -= 1
                return None

            return max(1, math.ceil((1 - bucket.tokens) / refill_rate))


login_limiter = TokenBucketLimiter()
upload_limiter = TokenBucketLimiter()
check_fix_limiter = TokenBucketLimiter()
flag_limiter = TokenBucketLimiter()


def _enforce_limit(
    limiter: TokenBucketLimiter,
    request: Request,
    scope: str,
    identity: str,
    capacity: int,
    period_seconds: int,
) -> None:
    client_ip = request.client.host if request.client is not None else "unknown"
    identity_key = sha256(identity.casefold().encode("utf-8")).hexdigest()
    retry_after = limiter.consume(
        (scope, client_ip, identity_key),
        capacity=capacity,
        period_seconds=period_seconds,
    )
    if retry_after is not None:
        raise AppError(
            429,
            "rate_limited",
            "Too many requests. Try again later.",
            headers={"Retry-After": str(retry_after)},
        )


def enforce_login_limit(request: Request, email: str) -> None:
    client_ip = request.client.host if request.client is not None else "unknown"
    email_key = sha256(email.casefold().encode("utf-8")).hexdigest()
    retry_after = login_limiter.consume(
        ("login", client_ip, email_key),
        capacity=10,
        period_seconds=60,
    )
    if retry_after is not None:
        raise AppError(
            429,
            "rate_limited",
            "Too many login attempts. Try again later.",
            headers={"Retry-After": str(retry_after)},
        )


def enforce_upload_limit(request: Request, user_id: str) -> None:
    _enforce_limit(upload_limiter, request, "upload", user_id, 20, 3600)


def enforce_check_fix_limit(request: Request, user_id: str) -> None:
    _enforce_limit(check_fix_limiter, request, "check_fix", user_id, 30, 3600)


def enforce_flag_limit(request: Request, user_id: str) -> None:
    _enforce_limit(flag_limiter, request, "flag", user_id, 10, 3600)
