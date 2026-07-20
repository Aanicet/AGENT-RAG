import time

import redis
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.status import HTTP_429_TOO_MANY_REQUESTS

from app.core.config import settings
from app.core.logging import logger

_redis_client: redis.Redis | None = None


def _get_redis() -> redis.Redis | None:
    global _redis_client
    if _redis_client is None:
        try:
            _redis_client = redis.from_url(settings.redis_url, socket_connect_timeout=1)
            _redis_client.ping()
        except redis.RedisError:
            logger.warning("Redis unavailable — rate limiting is disabled")
            _redis_client = None
    return _redis_client


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Fixed-window rate limiter backed by Redis (shared across workers).

    Falls back to allowing all requests if Redis is unreachable, so a broker
    outage never takes the API down.
    """

    def __init__(self, app, requests_per_minute: int = 120):
        super().__init__(app)
        self.requests_per_minute = requests_per_minute

    async def dispatch(self, request: Request, call_next) -> Response:
        client = _get_redis()
        if client is not None:
            client_ip = request.client.host if request.client else "unknown"
            window = int(time.time() // 60)
            key = f"ratelimit:{client_ip}:{window}"
            try:
                count = client.incr(key)
                client.expire(key, 60)
                if count > self.requests_per_minute:
                    return Response(
                        content='{"detail":"Too many requests. Please slow down."}',
                        status_code=HTTP_429_TOO_MANY_REQUESTS,
                        media_type="application/json",
                    )
            except redis.RedisError:
                logger.warning("Redis error during rate limiting — allowing request")

        return await call_next(request)
