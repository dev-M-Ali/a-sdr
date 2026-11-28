"""FastAPI app: health check, CORS and a catch-all that turns crashes into friendly JSON."""

import asyncio
import contextlib
import logging
from collections.abc import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.config import Settings, get_settings
from app.db import Database
from app.log_setup import install_redaction

logger = logging.getLogger("app")

FRIENDLY_ERROR = "Something went wrong on our side. Please try again in a moment."


class CatchAllErrors:
    """Turns any unhandled exception into a friendly JSON 500.

    Added before CORSMiddleware, so it sits *inside* it and the error response still
    carries CORS headers (Starlette's own error handler runs outside CORS).
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        started = False

        async def send_wrapper(message: Message) -> None:
            nonlocal started
            if message["type"] == "http.response.start":
                started = True
            await send(message)

        try:
            await self.app(scope, receive, send_wrapper)
        except Exception:
            logger.exception("Unhandled error on %s %s", scope.get("method"), scope.get("path"))
            if started:
                return  # a response is already under way; the connection just closes
            response = JSONResponse({"error": FRIENDLY_ERROR}, status_code=500)
            await response(scope, receive, send)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    install_redaction(settings.secret_values())
    db = Database(settings.database_url.get_secret_value() if settings.database_url else None)

    @contextlib.asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        # Migrations run in the background: the port opens at once, and a slow or
        # unreachable database never blocks start-up or /health.
        task = asyncio.create_task(db.migrate_in_background()) if db.configured else None
        yield
        if task is not None:
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task

    app = FastAPI(
        title="A-SDR",
        lifespan=lifespan,
        docs_url=None if settings.is_production else "/docs",
        redoc_url=None,
        openapi_url=None if settings.is_production else "/openapi.json",
    )
    app.add_middleware(CatchAllErrors)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
    )
    app.state.db = db

    llm_configured = settings.litellm_base_url is not None and settings.litellm_api_key is not None

    # HEAD too: uptime monitors often default to it.
    @app.api_route("/health", methods=["GET", "HEAD"], include_in_schema=False)
    async def health() -> dict[str, str]:
        # Never touches the database or the LLM: the keep-alive pinger calls it every
        # ~10 min, and either would burn Neon compute-hours or LLM budget (D-017, D-019).
        # The flags are in-memory state, so the smoke test can check the host's settings.
        if not db.configured:
            db_state = "unconfigured"
        else:
            db_state = "ready" if db.ready else "pending"
        return {
            "status": "ok",
            "commit": settings.render_git_commit,
            "db": db_state,
            "llm": "configured" if llm_configured else "missing",
        }

    return app


app = create_app()
