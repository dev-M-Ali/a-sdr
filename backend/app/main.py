"""FastAPI app: health check, CORS and a catch-all that turns crashes into friendly JSON."""

import asyncio
import contextlib
import logging
from collections.abc import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.agents.competitor_analyst import CompetitorAnalyst
from app.agents.emailer import Emailer
from app.agents.lead_finder import LeadFinder
from app.agents.main_agent import build_main_agent
from app.api import router
from app.config import Settings, get_settings
from app.db import Database
from app.limits import Limits
from app.llm import budget_left, build_client, main_agent_model, subagent_model
from app.log_setup import install_redaction
from app.runs import RunEngine
from app.tools.leads import Hunter, Leads
from app.tools.web_search import TOOL_NAME as SEARCH_TOOL
from app.tools.web_search import Tavily, WebSearch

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
    search = None
    if settings.tavily_api_key is not None:  # without a key the tool isn't offered
        search = WebSearch(
            tavily=Tavily(settings.tavily_api_key),
            max_per_run=settings.max_searches_per_run,
            per_day=settings.searches_per_day,
            searches_today=lambda: db.count_tool_calls_since(SEARCH_TOOL, 24),
        )
    leads = None
    if settings.hunter_api_key is not None:  # without a key the Lead Finder isn't offered
        leads = Leads(
            hunter=Hunter(settings.hunter_api_key),
            store=db,
            per_company=settings.leads_per_company,
            retries=settings.lead_retries,
            per_day=settings.lead_lookups_per_day,
            departments=settings.lead_departments,
        )
    lead_finder_factory = None
    if leads is not None:
        found_leads = leads

        def lead_finder_factory() -> LeadFinder:
            model = subagent_model(
                settings.model_lead_finder, settings, client=build_client(settings)
            )
            return LeadFinder(model, found_leads)

    engine = RunEngine(
        db=db,
        settings=settings,
        agent_factory=lambda: build_main_agent(
            main_agent_model(settings, client=build_client(settings))
        ),
        search=search,
        emailer_factory=lambda: Emailer(
            subagent_model(settings.model_emailer, settings, client=build_client(settings))
        ),
        lead_finder_factory=lead_finder_factory,
        analyst_factory=lambda: CompetitorAnalyst(
            subagent_model(
                settings.model_competitor_analyst, settings, client=build_client(settings)
            ),
            searches_per_call=settings.competitor_searches_per_run,
        ),
    )
    limits = Limits(
        settings,
        db,
        runs_here=lambda: engine.runs_here,
        budget_left=lambda: budget_left(settings),
    )

    async def start_up() -> None:
        await db.migrate_in_background()
        await engine.sweep_stale()

    @contextlib.asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        # Migrations run in the background: the port opens at once, and a slow or
        # unreachable database never blocks start-up or /health.
        task = asyncio.create_task(start_up()) if db.configured else None
        yield
        await engine.shutdown()  # running runs end as `interrupted`; event streams close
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
    app.state.engine = engine
    app.state.limits = limits
    app.include_router(router)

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
            "search": "configured" if settings.tavily_api_key is not None else "missing",
            "leads": "configured" if settings.hunter_api_key is not None else "missing",
        }

    return app


app = create_app()
