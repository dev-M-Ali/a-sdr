"""Chat API (M1; contract: docs/agents/main-agent.md).

Every refusal is a status code plus `{error_kind, message}` with friendly text. Checks run in
this order: input, limits, then writes, so a refused request leaves no row behind.
"""

from typing import Any, Final
from uuid import UUID

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response, StreamingResponse
from pydantic import BaseModel, Field

from app.db import Database, DatabaseUnavailableError
from app.limits import Limits, Refusal, client_ip
from app.llm import LLMNotConfiguredError
from app.run_errors import ErrorKind, friendly
from app.runs import RunEngine

MAX_INPUT_CHARS: Final = 1000
TITLE_CHARS: Final = 60
CHAT_LIST_SIZE: Final = 50

router = APIRouter(prefix="/api")


class MessageIn(BaseModel):
    text: str
    visitor_id: str = Field(pattern=r"^[A-Za-z0-9-]{8,64}$")


def refuse(kind: ErrorKind, status: int, n: int | None = None) -> JSONResponse:
    return JSONResponse({"error_kind": kind, "message": friendly(kind, n=n)}, status_code=status)


def _parts(request: Request) -> tuple[Database, RunEngine, Limits]:
    state = request.app.state
    return state.db, state.engine, state.limits


def _clean(text: str) -> str | JSONResponse:
    cleaned = text.strip()
    if not cleaned:
        return refuse("other", 422)
    if len(cleaned) > MAX_INPUT_CHARS:
        return refuse("input_too_long", 413, n=MAX_INPUT_CHARS)
    return cleaned


async def _limit(request: Request, limits: Limits, visitor_id: str) -> tuple[Refusal | None, str]:
    ip, source = client_ip(request)
    limits.log_source(ip, source)
    return await limits.check(visitor_id, ip), ip


async def _start(
    engine: RunEngine, limits: Limits, chat_id: UUID, text: str, visitor_id: str, ip: str
) -> dict[str, str]:
    run_id = await engine.start(chat_id, text)
    limits.record(visitor_id, ip)
    return {"chat_id": str(chat_id), "run_id": str(run_id)}


@router.get("/chats")
async def list_chats(request: Request) -> Any:
    db, _, _ = _parts(request)
    try:
        rows = await db.list_sessions(limit=CHAT_LIST_SIZE)
    except DatabaseUnavailableError:
        return refuse("unavailable", 503)
    return [{"id": str(r["id"]), "title": r["title"], "created_at": r["created_at"]} for r in rows]


@router.post("/chats", status_code=202)
async def create_chat(body: MessageIn, request: Request) -> Any:
    db, engine, limits = _parts(request)
    text = _clean(body.text)
    if isinstance(text, JSONResponse):
        return text
    try:
        engine.agent()  # fails fast, before any write, when the gateway isn't configured
        refusal, ip = await _limit(request, limits, body.visitor_id)
        if refusal is not None:
            return refuse(refusal.kind, refusal.status, refusal.n)
        chat_id = await db.create_session(text[:TITLE_CHARS])
        return await _start(engine, limits, chat_id, text, body.visitor_id, ip)
    except LLMNotConfiguredError:
        return refuse("not_configured", 503)
    except DatabaseUnavailableError:
        return refuse("unavailable", 503)


@router.post("/chats/{chat_id}/messages", status_code=202)
async def post_message(chat_id: UUID, body: MessageIn, request: Request) -> Any:
    db, engine, limits = _parts(request)
    text = _clean(body.text)
    if isinstance(text, JSONResponse):
        return text
    try:
        engine.agent()
        if not await db.session_exists(chat_id):
            return refuse("other", 404)
        await db.expire_stale_runs(message=friendly("interrupted"), session_id=chat_id)
        if engine.chat_running_here(chat_id) or await db.active_run(chat_id) is not None:
            return refuse("chat_busy", 409)
        refusal, ip = await _limit(request, limits, body.visitor_id)
        if refusal is not None:
            return refuse(refusal.kind, refusal.status, refusal.n)
        return await _start(engine, limits, chat_id, text, body.visitor_id, ip)
    except LLMNotConfiguredError:
        return refuse("not_configured", 503)
    except DatabaseUnavailableError:
        return refuse("unavailable", 503)


@router.get("/chats/{chat_id}/events")
async def chat_events(chat_id: UUID, request: Request, after: int = 0) -> Response:
    db, engine, _ = _parts(request)
    try:
        if not await db.session_exists(chat_id):
            return refuse("other", 404)
    except DatabaseUnavailableError:
        return refuse("unavailable", 503)
    return StreamingResponse(
        engine.stream(chat_id, after_id=max(after, 0)),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
