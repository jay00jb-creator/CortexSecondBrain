"""Fixed-window rate limiting backed by Redis."""

import time
from typing import Annotated

from fastapi import Depends, Request

from app.core.config import get_settings
from app.core.deps import WorkspaceContext, get_workspace_context
from app.core.errors import RateLimitedError
from app.core.redis import get_redis


def _check(key: str, limit: int) -> None:
    r = get_redis()
    window = int(time.time() // 60)
    redis_key = f"rl:{key}:{window}"
    pipe = r.pipeline()
    pipe.incr(redis_key)
    pipe.expire(redis_key, 90)
    count, _ = pipe.execute()
    if int(count) > limit:
        retry_after = 60 - int(time.time() % 60)
        raise RateLimitedError(
            f"Rate limit of {limit}/minute exceeded.", retry_after=retry_after
        )


def rate_limit(bucket: str, per_minute: int | None = None):
    """Dependency factory: workspace-scoped fixed-window limiter."""

    def dependency(ctx: Annotated[WorkspaceContext, Depends(get_workspace_context)]) -> None:
        settings = get_settings()
        limit = per_minute or settings.rate_limit_per_minute
        _check(f"{bucket}:ws:{ctx.workspace.id}", limit)

    return dependency


def rate_limit_ip(bucket: str, per_minute: int):
    """Dependency factory: client-IP fixed-window limiter for pre-auth endpoints
    (login/register have no workspace context to key on)."""

    def dependency(request: Request) -> None:
        client_ip = request.client.host if request.client else "unknown"
        _check(f"{bucket}:ip:{client_ip}", per_minute)

    return dependency
