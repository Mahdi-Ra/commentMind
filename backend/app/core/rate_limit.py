import time
from collections import defaultdict
from threading import Lock

from fastapi import HTTPException, status

from app.core.config import settings

_memory: dict[str, list[float]] = defaultdict(list)
_memory_lock = Lock()


async def check_widget_rate_limit(site_id: str, client_ip: str = "unknown", limit: int | None = None) -> None:
    """Bound traffic by both site and requester, including public widget traffic."""
    limit = limit or settings.WIDGET_RATE_LIMIT_PER_MINUTE
    keys = (f"widget:rl:site:{site_id}", f"widget:rl:ip:{site_id}:{client_ip}")
    now = time.time()
    window_start = now - 60

    try:
        import redis.asyncio as aioredis

        client = aioredis.from_url(settings.REDIS_URL, decode_responses=True)
        try:
            pipe = client.pipeline()
            for key in keys:
                member = f"{now}:{client_ip}"
                pipe.zremrangebyscore(key, 0, window_start)
                pipe.zadd(key, {member: now})
                pipe.zcard(key)
                pipe.expire(key, 120)
            results = await pipe.execute()
            counts = [results[index] for index in range(2, len(results), 4)]
            if any(count > limit for count in counts):
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Rate limit exceeded. Please try again later.",
                )
        finally:
            await client.aclose()
        return
    except HTTPException:
        raise
    except Exception:
        pass

    with _memory_lock:
        for key in keys:
            hits = [t for t in _memory[key] if t > window_start]
            if len(hits) >= limit:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Rate limit exceeded. Please try again later.",
                )
            hits.append(now)
            _memory[key] = hits


async def check_rate_limit(key: str, *, limit: int, window_seconds: int, message: str) -> None:
    """Shared account-rate limiter, backed by Redis with a process-local fallback."""
    namespaced_key = f"account:rl:{key}"
    now = time.time()
    window_start = now - window_seconds
    try:
        import redis.asyncio as aioredis

        client = aioredis.from_url(settings.REDIS_URL, decode_responses=True)
        try:
            pipe = client.pipeline()
            pipe.zremrangebyscore(namespaced_key, 0, window_start)
            pipe.zadd(namespaced_key, {str(now): now})
            pipe.zcard(namespaced_key)
            pipe.expire(namespaced_key, window_seconds + 60)
            results = await pipe.execute()
            if results[2] > limit:
                raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=message)
        finally:
            await client.aclose()
        return
    except HTTPException:
        raise
    except Exception:
        pass

    with _memory_lock:
        hits = [hit for hit in _memory[namespaced_key] if hit > window_start]
        if len(hits) >= limit:
            raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=message)
        hits.append(now)
        _memory[namespaced_key] = hits
