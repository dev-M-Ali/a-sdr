"""Chat, outbox and timers API (M1, M2, M5; contracts: docs/agents/main-agent.md, emailer.md).

Every refusal is a status code plus `{error_kind, message}` with friendly text. Checks run in
this order: input, limits, then writes, so a refused request leaves no row behind.
"""

import contextlib
from typing import Any, Final
from uuid import UUID

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response, StreamingResponse
from pydantic import BaseModel, Field

from app.db import Database, DatabaseUnavailableError
from app.limits import Limits, client_ip
from app.llm import LLMNotConfiguredError
from app.run_errors import ErrorKind, friendly
from app.runs import RunEngine
from app.timers import TZ_MAX_CHARS
from app.tools.leads import for_public, mask_addresses

MAX_INPUT_CHARS: Final = 1000
TITLE_CHARS: Final = 60
CHAT_LIST_SIZE: Final = 50
OUTBOX_SIZE: Final = 50

router = APIRouter(prefix="/api")


VISITOR_PATTERN: Final = r"^[A-Za-z0-9-]{8,64}$"


class MessageIn(BaseModel):
    text: str
    visitor_id: str = Field(pattern=VISITOR_PATTERN)
    tz: str | None = Field(default=None, max_length=TZ_MAX_CHARS)  # the browser's IANA zone


class TimerRunIn(BaseModel):
    visitor_id: str = Field(pattern=VISITOR_PATTERN)
    tz: str | None = Field(default=None, max_length=TZ_MAX_CHARS)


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


async def _admit(
    request: Request, text: str, visitor_id: str, chat_id: UUID | None, tz: str | None
) -> Any:
    """Checks the limits and starts the run under one lock, so parallel requests can't all pass
    a limit before any of them is counted. Starts are rare, so serialising them is cheap."""
    db, engine, limits = _parts(request)
    async with limits.admission:
        if chat_id is not None:
            await db.expire_stale_runs(message=friendly("interrupted"), session_id=chat_id)
            if engine.chat_running_here(chat_id) or await db.active_run(chat_id) is not None:
                return refuse("chat_busy", 409)
        ip, source = client_ip(request)
        limits.log_source(ip, source)
        refusal = await limits.check(visitor_id, ip)
        if refusal is not None:
            return refuse(refusal.kind, refusal.status, refusal.n)
        if chat_id is None:
            chat_id = await db.create_session(text[:TITLE_CHARS])
        run_id = await engine.start(chat_id, text, tz=tz)
        limits.record(visitor_id, ip)
        return {"chat_id": str(chat_id), "run_id": str(run_id)}


@router.get("/chats")
async def list_chats(request: Request) -> Any:
    db, _, _ = _parts(request)
    try:
        rows = await db.list_sessions(limit=CHAT_LIST_SIZE)
    except DatabaseUnavailableError:
        return refuse("unavailable", 503)
    return [
        {
            "id": str(r["id"]),
            "title": r["title"],
            "created_at": r["created_at"],
            "recorded": r.get("recorded_label"),  # the recorded run's label (D-057), else null
        }
        for r in rows
    ]


@router.get("/outbox")
async def list_outbox(request: Request) -> Any:
    """Sandbox mail: every email the agents sent, newest first (D-034); no real inbox reached."""
    db, engine, _ = _parts(request)
    try:
        rows = await db.list_emails(limit=OUTBOX_SIZE)
    except DatabaseUnavailableError:
        return refuse("unavailable", 503)
    show_full = engine.settings.show_full_emails
    return [
        {
            "id": r["id"],
            "chat_id": str(r["session_id"]),
            "created_at": r["created_at"],
            # A lead's address is masked unless SHOW_FULL_EMAILS (D-050); stored data is true.
            **(for_public("email", r["data"], show_full=show_full).get("email") or {}),
        }
        for r in rows
    ]


@router.post("/chats", status_code=202)
async def create_chat(body: MessageIn, request: Request) -> Any:
    _, engine, _ = _parts(request)
    text = _clean(body.text)
    if isinstance(text, JSONResponse):
        return text
    try:
        engine.agent()  # fails fast, before any write, when the gateway isn't configured
        return await _admit(request, text, body.visitor_id, chat_id=None, tz=body.tz)
    except LLMNotConfiguredError:
        return refuse("not_configured", 503)
    except DatabaseUnavailableError:
        return refuse("unavailable", 503)


@router.post("/chats/{chat_id}/messages", status_code=202)
async def post_message(chat_id: UUID, body: MessageIn, request: Request) -> Any:
    db, engine, _ = _parts(request)
    text = _clean(body.text)
    if isinstance(text, JSONResponse):
        return text
    try:
        engine.agent()
        recorded = await db.session_recorded(chat_id)
        if recorded is None:
            return refuse("not_found", 404)
        if recorded:  # the recorded run is read-only (D-057), refused before any limit counts
            return refuse("recorded_chat", 409)
        return await _admit(request, text, body.visitor_id, chat_id=chat_id, tz=body.tz)
    except LLMNotConfiguredError:
        return refuse("not_configured", 503)
    except DatabaseUnavailableError:
        return refuse("unavailable", 503)


@router.get("/chats/{chat_id}/events")
async def chat_events(chat_id: UUID, request: Request, after: int = 0) -> Response:
    db, engine, _ = _parts(request)
    try:
        if not await db.session_exists(chat_id):
            return refuse("not_found", 404)
    except DatabaseUnavailableError:
        return refuse("unavailable", 503)
    return StreamingResponse(
        engine.stream(chat_id, after_id=max(after, 0)),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


def _already_ran(timer: dict[str, Any]) -> JSONResponse:
    """`timer_ran`, with the chat it ran in, so the browser can open it."""
    ran_in = timer["ran_session_id"] or timer["session_id"]
    return JSONResponse(
        {"error_kind": "timer_ran", "message": friendly("timer_ran"), "chat_id": str(ran_in)},
        status_code=409,
    )


def _iso(value: Any) -> str | None:
    return None if value is None else value.isoformat()


@router.get("/timers")
async def list_timers(request: Request) -> Any:
    """Every visitor's timers (D-054: public): due ones, upcoming ones, then recently ran."""
    db, engine, _ = _parts(request)
    show_full = engine.settings.show_full_emails
    try:
        rows = await db.list_timers()
    except DatabaseUnavailableError:
        return refuse("unavailable", 503)
    return [
        {
            "id": str(r["id"]),
            "chat_id": str(r["session_id"]),
            "chat_title": r["chat_title"],
            "label": r["label"],
            # Addresses masked, as in the chat's timer card (D-020, D-050).
            "prompt": r["prompt"] if show_full else mask_addresses(r["prompt"]),
            "due_at": _iso(r["due_at"]),
            "status": r["status"],
            "ran_chat_id": None if r["ran_session_id"] is None else str(r["ran_session_id"]),
            "ran_at": _iso(r["ran_at"]),
        }
        for r in rows
    ]


@router.post("/timers/{timer_id}/run", status_code=202)
async def run_timer(timer_id: UUID, body: TimerRunIn, request: Request) -> Any:
    """Runs a timer's prompt as a scheduled message (D-054): due or not ("Run now"), once, under
    the clicking visitor's limits. The claim is one database statement, so the first click wins
    across servers; a run that fails to start releases the claim."""
    db, engine, limits = _parts(request)
    try:
        engine.agent()  # fails fast, before any write, when the gateway isn't configured
        async with limits.admission:
            timer = await db.get_timer(timer_id)
            if timer is None or timer["expired"]:
                return refuse("timer_not_found", 404)
            if timer["status"] != "pending":
                return _already_ran(timer)
            chat_id: UUID | None = None if timer["new_chat"] else timer["session_id"]
            if chat_id is not None:
                await db.expire_stale_runs(message=friendly("interrupted"), session_id=chat_id)
                if engine.chat_running_here(chat_id) or await db.active_run(chat_id) is not None:
                    return refuse("chat_busy", 409)
            ip, source = client_ip(request)
            limits.log_source(ip, source)
            refusal = await limits.check(body.visitor_id, ip)
            if refusal is not None:
                return refuse(refusal.kind, refusal.status, refusal.n)
            if chat_id is None:
                # Created before the claim; only a race between two servers can leave it empty.
                chat_id = await db.create_session(timer["label"][:TITLE_CHARS])
            if not await db.claim_timer(timer_id, chat_id):  # another server won the race
                return _already_ran(await db.get_timer(timer_id) or timer)
            scheduled = {
                "timer_id": str(timer_id),
                "label": timer["label"],
                "set_at": _iso(timer["created_at"]),
            }
            try:
                run_id = await engine.start(
                    chat_id, timer["prompt"], tz=body.tz, scheduled=scheduled
                )
            except BaseException:
                with contextlib.suppress(DatabaseUnavailableError):
                    await db.release_timer(timer_id, chat_id)
                raise
            limits.record(body.visitor_id, ip)
            return {"chat_id": str(chat_id), "run_id": str(run_id)}
    except LLMNotConfiguredError:
        return refuse("not_configured", 503)
    except DatabaseUnavailableError:
        return refuse("unavailable", 503)
