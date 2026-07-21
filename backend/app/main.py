import uuid

import structlog
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.api.v1.router import api_v1
from app.core.config import get_settings
from app.core.db import get_engine
from app.core.errors import register_error_handlers
from app.core.logging import configure_logging, get_logger

configure_logging()
log = get_logger("api")


def create_app() -> FastAPI:
    settings = get_settings()
    if settings.environment == "production" and (
        settings.auth_secret == "dev-only-secret-change-me" or len(settings.auth_secret) < 32
    ):
        raise RuntimeError(
            "Refusing to start in production with a default or short AUTH_SECRET. "
            "Set AUTH_SECRET to a random value of at least 32 characters."
        )
    app = FastAPI(
        title="Cortex API",
        version="0.1.0",
        description="Second Brain — knowledge capture, search, and AI. Phase 1.",
        openapi_url="/api/v1/openapi.json",
        docs_url="/api/v1/docs",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_error_handlers(app)
    app.include_router(api_v1)

    @app.middleware("http")
    async def request_context(request: Request, call_next):
        request_id = request.headers.get("x-request-id", uuid.uuid4().hex[:16])
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(request_id=request_id, path=request.url.path)
        response = await call_next(request)
        response.headers["X-Request-Id"] = request_id
        return response

    @app.get("/healthz", include_in_schema=False)
    def healthz():
        return {"status": "ok"}

    @app.get("/readyz", include_in_schema=False)
    def readyz():
        with get_engine().connect() as conn:
            conn.execute(text("SELECT 1"))
        from app.core.redis import get_redis

        get_redis().ping()
        return {"status": "ready"}

    return app


app = create_app()
