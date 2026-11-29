"""Run engine (D-042) with a scripted, streamed model and an in-memory database."""

import asyncio
import json
from collections.abc import AsyncGenerator, AsyncIterator
from datetime import UTC, datetime, timedelta
from typing import Any, cast
from uuid import UUID
from zoneinfo import ZoneInfo

import httpx2
import pytest
from pydantic_ai.exceptions import ModelHTTPError
from pydantic_ai.messages import ModelMessage, ModelRequest, ModelResponse, TextPart, UserPromptPart
from pydantic_ai.models.function import AgentInfo, DeltaToolCall, FunctionModel

from app import runs
from app.agents.emailer import Emailer
from app.agents.main_agent import BRIEF_TOOL, build_main_agent
from app.config import Settings
from app.db import DatabaseUnavailableError
from app.run_errors import friendly
from app.runs import PUBLIC_KINDS, RunEngine
from app.tools.web_search import WebSearch
from tests.fake_db import FakeDatabase
from tests.fake_tavily import FakeTavily, found, make_search, result

# A text chunk, ("tool", name, args), ("sleep", seconds) or ("raise", exception).
Chunk = Any

BRIEF: dict[str, Any] = {
    "company": "Example Co",
    "website": "example.com",
    "about": [
        {"id": "F1", "text": "Sells widgets.", "quote": "We sell widgets", "source_id": "S1"}
    ],
    "signals": [],
    "fit": {
        "explanation": "They build software.",
        "based_on": ["F1"],
        "verdict": "possible",
        "ssi_services": ["Software development"],
    },
    "angle": "Ask about widgets.",
    "gaps": [],
}


def streamed_model(
    *turns: list[Chunk] | BaseException, seen: list[list[ModelMessage]] | None = None
) -> FunctionModel:
    """Each turn is one model response: text chunks, ("tool", name, args), ("sleep", s), or
    ("raise", exc) part-way through; or an exception raised before anything streams."""
    queue = list(turns)

    async def stream(messages: list[ModelMessage], info: AgentInfo) -> AsyncIterator[Any]:
        if seen is not None:
            seen.append(list(messages))
        turn = queue.pop(0)
        if isinstance(turn, BaseException):
            raise turn
        for index, chunk in enumerate(turn):
            if isinstance(chunk, str):
                yield chunk
            elif chunk[0] == "tool":
                name, args = chunk[1], chunk[2]
                yield {
                    index: DeltaToolCall(
                        name=name, json_args=json.dumps(args), tool_call_id=f"c{index}"
                    )
                }
            elif chunk[0] == "sleep":
                await asyncio.sleep(chunk[1])
            elif chunk[0] == "raise":
                raise chunk[1]

    return FunctionModel(stream_function=stream)


def make_engine(
    model: FunctionModel,
    *,
    timeout: float = 240.0,
    search: WebSearch | None = None,
    emailer: Emailer | None = None,
) -> tuple[RunEngine, FakeDatabase]:
    # Tools are withdrawn when under 60 s remain, so a short timeout means no tools.
    db = FakeDatabase()
    settings = Settings(_env_file=None, run_timeout_s=timeout)
    engine = RunEngine(
        db=db.as_db(),
        settings=settings,
        agent_factory=lambda: build_main_agent(model),
        search=search,
        emailer_factory=None if emailer is None else lambda: emailer,
    )
    return engine, db


def kinds(db: FakeDatabase) -> list[str]:
    return [e["kind"] for e in db.events]


def saved(db: FakeDatabase, kind: str) -> list[dict[str, Any]]:
    return [e["data"] for e in db.events if e["kind"] == kind]


def drain(queue: asyncio.Queue[dict[str, Any] | None]) -> list[dict[str, Any] | None]:
    items = []
    while not queue.empty():
        items.append(queue.get_nowait())
    return items


async def run_once(engine: RunEngine, chat: UUID, text: str) -> UUID:
    run_id = await engine.start(chat, text)
    await engine.wait(run_id)
    return run_id


@pytest.mark.anyio
async def test_text_run_saves_and_publishes_events_in_order() -> None:
    model = streamed_model(
        [("tool", "plan_update", {"steps": [{"title": "Answer", "status": "doing"}]})],
        ["SSI ", "builds software."],
    )
    engine, db = make_engine(model)
    chat = await db.create_session("t")
    sub = engine.hub.subscribe(chat)

    run_id = await run_once(engine, chat, "What does SSI do?")

    # The model left its step "doing"; a finished run ticks the plan off before the answer.
    assert kinds(db) == ["user_message", "run_started", "plan", "plan", "message", "run_finished"]
    assert saved(db, "plan")[-1] == {"steps": [{"title": "Answer", "status": "done"}]}
    assert saved(db, "message") == [{"text": "SSI builds software.", "partial": False}]
    assert saved(db, "run_finished") == [{"status": "done"}]
    assert db.runs[run_id]["status"] == "done"
    assert db.runs[run_id]["usage"]["requests"] == 2

    published = [e for e in drain(sub.queue) if e is not None]
    deltas = "".join(e["text"] for e in published if e["type"] == "text_delta")
    assert deltas == "SSI builds software."
    assert [e["type"] for e in published if "id" in e] == kinds(db)
    # Public events never carry a model name (the gateway's streamed one is internal AWS data).
    dump = json.dumps(published + db.events, default=str)
    assert '"model' not in dump and model.model_name not in dump


@pytest.mark.anyio
async def test_unsourced_brief_is_checked_and_downgraded() -> None:
    engine, db = make_engine(
        streamed_model([("tool", BRIEF_TOOL, {"brief": BRIEF})], ["Saved the brief."])
    )
    chat = await db.create_session("t")
    await run_once(engine, chat, "Research Example Co")

    assert kinds(db) == [
        "user_message",
        "run_started",
        "writing",
        "brief",
        "message",
        "run_finished",
    ]
    assert saved(db, "run_finished")[0]["status"] == "done"
    [data] = saved(db, "brief")
    assert data["check"] == {
        "verified": 0,
        "total": 1,
        "removed": [{"id": "F1", "reason": "cites a source this run didn't find"}],
    }
    assert data["brief"]["about"] == []
    assert data["brief"]["website"] is None
    assert data["brief"]["fit"]["verdict"] == "insufficient_evidence"
    assert data["brief"]["angle"] == ""  # it rested on the removed fact


@pytest.mark.anyio
async def test_research_run_checks_the_brief_against_the_search_results() -> None:
    page = result(
        1, url="https://www.example.com/", content="Example Co: We sell widgets to shops."
    )
    model = streamed_model(
        [("tool", "web_search", {"query": "Example Co", "recent_only": False})],
        [("tool", BRIEF_TOOL, {"brief": BRIEF})],
        ["Saved the brief."],
    )
    engine, db = make_engine(model, search=make_search(FakeTavily(found(page))))
    chat = await db.create_session("t")
    await run_once(engine, chat, "Research Example Co")

    assert kinds(db) == [
        "user_message",
        "run_started",
        "tool_started",
        "tool_finished",
        "writing",
        "brief",
        "message",
        "run_finished",
    ]
    assert saved(db, "run_finished")[0]["status"] == "done"
    [data] = saved(db, "brief")
    assert data["check"] == {"verified": 1, "total": 1, "removed": []}
    assert data["brief"]["website"] == "example.com"
    assert data["brief"]["about"][0]["source"]["url"] == "https://www.example.com/"
    assert data["brief"]["fit"]["verdict"] == "possible"


@pytest.mark.anyio
async def test_search_quota_error_ends_the_run_early() -> None:
    model = streamed_model(
        [("tool", "web_search", {"query": "Example Co", "recent_only": False})],
        ["Never written."],
    )
    engine, db = make_engine(model, search=make_search(FakeTavily(httpx2.Response(432))))
    chat = await db.create_session("t")
    await run_once(engine, chat, "Research Example Co")

    assert kinds(db) == [
        "user_message",
        "run_started",
        "tool_started",
        "tool_finished",
        "run_finished",
    ]
    [finished] = saved(db, "run_finished")
    assert finished["error_kind"] == "search_unavailable"
    assert finished["message"] == friendly("search_unavailable")


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("error", "kind"),
    [
        (ModelHTTPError(429, "m"), "rate_limit"),
        (ModelHTTPError(400, "m", body='{"error": "Budget has been exceeded"}'), "budget"),
        (ModelHTTPError(503, "m"), "unavailable"),
    ],
)
async def test_failed_run_keeps_partial_text_and_says_why(error: Exception, kind: str) -> None:
    engine, db = make_engine(streamed_model(["Partial ", "answer", ("raise", error)]))
    chat = await db.create_session("t")
    run_id = await run_once(engine, chat, "hi")

    assert saved(db, "message") == [{"text": "Partial answer", "partial": True}]
    [finished] = saved(db, "run_finished")
    assert finished["status"] == "failed" and finished["error_kind"] == kind
    assert finished["message"] == friendly(kind)  # type: ignore[arg-type]
    assert db.runs[run_id]["status"] == "failed"


@pytest.mark.anyio
async def test_run_timeout() -> None:
    engine, db = make_engine(streamed_model([("sleep", 5)]), timeout=0.3)
    chat = await db.create_session("t")
    await run_once(engine, chat, "hi")
    assert saved(db, "run_finished")[0]["error_kind"] == "timeout"


@pytest.mark.anyio
async def test_next_turn_gets_compact_history() -> None:
    seen: list[list[ModelMessage]] = []
    engine, db = make_engine(streamed_model(["First answer."], ["Second answer."], seen=seen))
    chat = await db.create_session("t")
    await run_once(engine, chat, "First question?")
    await run_once(engine, chat, "Second question?")

    history = seen[1]
    assert isinstance(history[0], ModelRequest)
    assert isinstance(history[0].parts[0], UserPromptPart)
    assert history[0].parts[0].content == "First question?"
    assert isinstance(history[1], ModelResponse)
    assert isinstance(history[1].parts[0], TextPart)
    assert history[1].parts[0].content == "First answer."


@pytest.mark.anyio
async def test_text_from_two_responses_is_split_into_paragraphs() -> None:
    plan = {"steps": [{"title": "Answer", "status": "doing"}]}
    engine, db = make_engine(
        streamed_model(["Let me check.", ("tool", "plan_update", plan)], ["Done."])
    )
    chat = await db.create_session("t")
    sub = engine.hub.subscribe(chat)
    await run_once(engine, chat, "hi")
    deltas = [e["text"] for e in drain(sub.queue) if e is not None and e["type"] == "text_delta"]
    assert "".join(deltas) == "Let me check.\n\nDone."


@pytest.mark.anyio
async def test_parallel_saves_are_published_in_id_order(monkeypatch: pytest.MonkeyPatch) -> None:
    # Parallel tool calls save at once; the first insert is the slower one here.
    engine, db = make_engine(streamed_model())
    chat = await db.create_session("t")
    run_id = await db.create_run(chat, timeout_s=60)
    insert, delays = db.append_event, [0.05, 0.0]

    async def slow_first(*args: Any, **kwargs: Any) -> int:
        event_id = await insert(*args, **kwargs)
        await asyncio.sleep(delays.pop(0))
        return event_id

    monkeypatch.setattr(db, "append_event", slow_first)
    sub = engine.hub.subscribe(chat)
    await asyncio.gather(
        engine.save(chat, run_id, "plan", {"steps": []}),
        engine.save(chat, run_id, "tool_started", {}),
    )
    assert [e["id"] for e in drain(sub.queue) if e is not None] == [1, 2]


@pytest.mark.anyio
async def test_failed_start_does_not_leave_the_chat_busy(monkeypatch: pytest.MonkeyPatch) -> None:
    engine, db = make_engine(streamed_model())
    chat = await db.create_session("t")

    async def down(*args: Any, **kwargs: Any) -> int:
        raise DatabaseUnavailableError("down")

    monkeypatch.setattr(db, "append_event", down)
    with pytest.raises(DatabaseUnavailableError):
        await engine.start(chat, "hi")
    assert await db.active_run(chat) is None and engine.runs_here == 0


@pytest.mark.anyio
async def test_shutdown_interrupts_running_runs() -> None:
    engine, db = make_engine(streamed_model([("sleep", 10)]))
    chat = await db.create_session("t")
    run_id = await engine.start(chat, "hi")
    await asyncio.sleep(0.05)
    await engine.shutdown()

    assert db.runs[run_id]["status"] == "interrupted"
    assert saved(db, "run_finished")[0]["error_kind"] == "interrupted"


# --- the event stream ---


async def next_item(stream: AsyncIterator[str]) -> str:
    return await asyncio.wait_for(anext(stream), timeout=2)


@pytest.mark.anyio
async def test_stream_loses_nothing_published_during_the_replay() -> None:
    engine, db = make_engine(streamed_model(["x"]))
    chat = await db.create_session("t")
    run_id = await db.create_run(chat, timeout_s=60)
    await engine.save(chat, run_id, "user_message", {"text": "old"})  # id 1
    db.read_gate = asyncio.Event()  # the replay read is slow...
    stream = engine.stream(chat, after_id=0)
    first = asyncio.create_task(next_item(stream))
    await asyncio.sleep(0.05)
    await engine.save(chat, run_id, "plan", {"steps": []})  # ...and id 2 lands meanwhile
    db.read_gate.set()

    assert (await first).startswith("id: 1\n")
    assert (await next_item(stream)).startswith("id: 2\n")


@pytest.mark.anyio
async def test_stream_sends_an_event_once_when_it_is_both_saved_and_live() -> None:
    engine, db = make_engine(streamed_model(["x"]))
    chat = await db.create_session("t")
    run_id = await db.create_run(chat, timeout_s=60)

    async def save_during_read() -> None:
        await engine.save(chat, run_id, "plan", {"steps": []})  # in the queue and the replay

    db.before_read = save_during_read
    stream = engine.stream(chat, after_id=0)
    assert (await next_item(stream)).startswith("id: 1\n")
    await engine.save(chat, run_id, "writing", {})
    assert (await next_item(stream)).startswith("id: 2\n")  # not a second copy of id 1


@pytest.mark.anyio
async def test_stream_polls_for_a_run_on_another_server(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(runs, "REMOTE_POLL_S", 0.05)
    engine, db = make_engine(streamed_model(["x"]))
    chat = await db.create_session("t")
    run_id = await db.create_run(chat, timeout_s=60)  # running, but not on this server
    stream = engine.stream(chat, after_id=0)
    pending = asyncio.create_task(next_item(stream))
    await asyncio.sleep(0.1)
    await db.append_event(chat, run_id=run_id, agent="main", kind="plan", data={"steps": []})
    assert (await pending).startswith("id: 1\n")


@pytest.mark.anyio
async def test_stream_heartbeat_and_close(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(runs, "HEARTBEAT_S", 0.05)
    engine, db = make_engine(streamed_model(["x"]))
    chat = await db.create_session("t")
    stream = engine.stream(chat, after_id=0)
    assert await next_item(stream) == ": ping\n\n"
    engine.hub.close_all()
    with pytest.raises(StopAsyncIteration):
        await next_item(stream)


@pytest.mark.anyio
async def test_stream_ends_when_a_slow_client_overflows(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(runs, "QUEUE_SIZE", 1)
    monkeypatch.setattr(runs, "HEARTBEAT_S", 0.05)
    engine, db = make_engine(streamed_model(["x"]))
    chat = await db.create_session("t")
    stream = engine.stream(chat, after_id=0)
    pending = asyncio.create_task(next_item(stream))
    await asyncio.sleep(0.01)
    for _ in range(3):
        engine.hub.publish(chat, {"type": "text_delta", "text": "a"})
    assert (await pending).startswith("data: ")
    with pytest.raises(StopAsyncIteration):
        while True:
            await next_item(stream)


@pytest.mark.anyio
async def test_stale_run_shows_as_interrupted_in_the_stream() -> None:
    engine, db = make_engine(streamed_model(["x"]))
    chat = await db.create_session("t")
    await db.create_run(chat, timeout_s=-120)  # its server died long ago
    stream = engine.stream(chat, after_id=0)
    event = json.loads((await next_item(stream)).split("data: ", 1)[1])
    assert event["type"] == "run_finished" and event["error_kind"] == "interrupted"


def test_settings_defaults_from_the_m3_t6_measurements() -> None:
    settings = Settings(_env_file=None)
    # 300 s: the owner's choice for M4's longer chains (main-agent.md, budget math).
    assert (settings.run_timeout_s, settings.runs_per_day) == (300.0, 15)
    assert settings.searches_per_day == 120  # O-30


EMAIL_BODY = (
    "Hi Sam,\n\nCongratulations on the widget launch. Launches like that usually bring a wave of "
    "software work, from the ordering tools to the data platforms behind them, and teams are "
    "often stretched thin right after.\n\nSSI builds this kind of software, with dedicated teams "
    "that can start quickly beside your own engineers.\n\nWould a 20-minute call next week be "
    "useful to see whether we could help?"
)


def emailer_model() -> FunctionModel:
    def respond(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        from pydantic_ai.messages import ToolCallPart

        draft = {"subject": "Your widget launch", "body": EMAIL_BODY, "uses": ["F1"]}
        return ModelResponse(parts=[ToolCallPart("return_email", draft)])

    return FunctionModel(respond)


@pytest.mark.anyio
async def test_one_message_runs_research_brief_emailer_and_reply() -> None:
    page = result(
        1, url="https://www.example.com/", content="Example Co: We sell widgets to shops."
    )
    model = streamed_model(
        [("tool", "web_search", {"query": "Example Co", "recent_only": False})],
        [("tool", BRIEF_TOOL, {"brief": BRIEF})],
        [("tool", "emailer", {"to_email": "sam@example.com", "to_name": "Sam"})],
        ["Saved the brief and the email."],
    )
    engine, db = make_engine(
        model, search=make_search(FakeTavily(found(page))), emailer=Emailer(emailer_model())
    )
    chat = await db.create_session("t")
    run_id = await run_once(engine, chat, "Research Example Co and email Sam at sam@example.com")

    assert kinds(db) == [
        "user_message",
        "run_started",
        "tool_started",
        "tool_finished",
        "writing",
        "brief",
        "handoff_started",
        "email",
        "handoff_finished",
        "message",
        "run_finished",
    ]
    [email] = saved(db, "email")
    assert email["email"]["to_email"] == "sam@example.com"
    assert saved(db, "handoff_finished")[0]["status"] == "ok"
    assert db.runs[run_id]["status"] == "done"
    assert db.runs[run_id]["usage"]["requests"] == 5  # 4 main-agent requests + 1 Emailer

    # The next turn's compact history: the user's text, then one answer with the email line.
    history = await engine._history(chat)
    assert len(history) == 2
    answer = str(history[1].parts[0].content)  # type: ignore[union-attr]
    assert "Prospect brief: Example Co" in answer
    assert "(The Emailer's email to Sam went to Sandbox mail: " in answer
    assert '"Your widget launch"' in answer and answer.endswith("Saved the brief and the email.")


@pytest.mark.anyio
async def test_a_follow_up_email_uses_the_chats_earlier_brief() -> None:
    page = result(
        1, url="https://www.example.com/", content="Example Co: We sell widgets to shops."
    )
    model = streamed_model(
        [("tool", "web_search", {"query": "Example Co", "recent_only": False})],
        [("tool", BRIEF_TOOL, {"brief": BRIEF})],
        ["Saved the brief."],
        [("tool", "emailer", {"to_email": "sam@example.com"})],
        ["Done."],
    )
    engine, db = make_engine(
        model, search=make_search(FakeTavily(found(page))), emailer=Emailer(emailer_model())
    )
    chat = await db.create_session("t")
    await run_once(engine, chat, "Research Example Co")
    await run_once(engine, chat, "Here's their rep: sam@example.com. Send them an email.")

    assert len(saved(db, "email")) == 1
    assert saved(db, "email")[0]["email"]["to_name"] is None  # no name was given


@pytest.mark.anyio
async def test_leads_reach_the_next_turns_history_and_the_emailers_context() -> None:
    engine, db = make_engine(streamed_model(["ok"]))
    chat = await db.create_session("leads")
    run = await db.create_run(chat, timeout_s=60)
    contact = {
        "id": "L1",
        "name": "Jane Doe",
        "position": "CTO",
        "email": "j•••@formlabs.com",
    }
    await db.append_event(chat, run_id=run, agent="main", kind="user_message", data={"text": "x"})
    await db.append_event(
        chat,
        run_id=run,
        agent="main",
        kind="leads",
        data={"company": "Formlabs", "domain": "formlabs.com", "contacts": [contact]},
    )
    await db.finish_run(run, status="done", usage={})

    history = await engine._history(chat)
    answer = str(history[1].parts[0].content)  # type: ignore[union-attr]
    assert "Lead Finder verified" in answer and "Jane Doe, CTO (L1)" in answer
    assert "formlabs.com" not in answer  # no address reaches the model
    _, _, leads, _, _, _ = await engine._chat_context(chat)
    assert leads == [{"company": "Formlabs", **contact}]  # the Emailer checks the company
    assert "leads" in PUBLIC_KINDS  # so a refresh replays the leads card


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("show_full", "shown"),
    [(False, "j\u2022\u2022\u2022@formlabs.com"), (True, "jane.doe@formlabs.com")],
)
async def test_the_stream_masks_leads_addresses_live_and_in_the_replay(
    show_full: bool, shown: str
) -> None:
    db = FakeDatabase()
    engine = RunEngine(
        db=db.as_db(),
        settings=Settings(_env_file=None, show_full_emails=show_full),
        agent_factory=lambda: build_main_agent(streamed_model(["ok"])),
    )
    chat = await db.create_session("t")
    run = await db.create_run(chat, timeout_s=60)
    contacts = [{"id": "L1", "name": "Jane Doe", "email": "jane.doe@formlabs.com"}]
    data = {"company": "Formlabs", "domain": "formlabs.com", "contacts": contacts}
    sub = engine.hub.subscribe(chat)
    await engine.save(chat, run, "leads", data)  # live
    live = sub.queue.get_nowait()
    assert live is not None and live["contacts"][0]["email"] == shown
    assert db.events[-1]["data"]["contacts"][0]["email"] == "jane.doe@formlabs.com"  # stored
    await db.finish_run(run, status="done", usage={})
    engine.hub.unsubscribe(chat, sub)

    # The replay after a refresh (stream is an async generator, so it can be closed).
    stream = cast(AsyncGenerator[str], engine.stream(chat, after_id=0))
    replayed = ""
    async for chunk in stream:
        replayed += chunk
        if "leads" in chunk:
            break
    await stream.aclose()
    assert shown in replayed and ("jane.doe@" in replayed) is show_full


@pytest.mark.anyio
async def test_a_battlecard_reaches_the_next_turns_history_context_and_replay() -> None:
    engine, db = make_engine(streamed_model(["unused"]))
    chat = await db.create_session("t")
    run_id = await db.create_run(chat, timeout_s=60)
    card = {
        "prospect": "Gymshark",
        "competitors": [{"name": "Endava"}, {"name": "Globant"}],
        "named": [],
        "win_points": [{"id": "W1", "text": "Smart Pods add a team.", "basis": []}],
        "gaps": [],
        "check": {"verified": 2, "total": 2, "removed": []},
    }
    rows: list[tuple[str, dict[str, Any]]] = [
        ("user_message", {"text": "Who competes with us for Gymshark?"}),
        ("competitors", card),
        ("message", {"text": "Here is the battlecard.", "partial": False}),
    ]
    for kind, data in rows:
        await db.append_event(chat, agent="main", kind=kind, data=data, run_id=run_id)
    await db.finish_run(run_id, status="done", usage={})

    history = await engine._history(chat)
    answer = str(history[1].parts[0].content)  # type: ignore[union-attr]
    assert "compared SSI with Endava and Globant for Gymshark" in answer
    assert "W1 Smart Pods add a team." in answer
    _, _, _, battlecard, _, _ = await engine._chat_context(chat)
    assert battlecard is not None and battlecard["prospect"] == "Gymshark"
    assert "competitors" in runs.PUBLIC_KINDS


# --- timers (M5, D-054) ---


@pytest.mark.anyio
async def test_a_run_schedules_a_timer_in_the_users_time_zone() -> None:
    karachi = ZoneInfo("Asia/Karachi")
    day = (datetime.now(karachi) + timedelta(days=2)).date()
    seen: list[list[ModelMessage]] = []
    model = streamed_model(
        [
            (
                "tool",
                "schedule_timer",
                {
                    "prompt": "Send L1 a follow-up email about the first one.",
                    "label": "Follow-up to Example Co",
                    "at_local": f"{day.isoformat()}T09:00",
                },
            )
        ],
        ["Set a follow-up for Monday at 9."],
        seen=seen,
    )
    engine, db = make_engine(model)
    chat = await db.create_session("t")
    run_id = await engine.start(chat, "Follow up later", tz="Asia/Karachi")
    await engine.wait(run_id)

    first_turn = seen[0][-1].parts[-1]
    assert isinstance(first_turn, UserPromptPart)
    assert str(first_turn.content).startswith("<now>") and "Asia/Karachi" in str(first_turn.content)
    assert saved(db, "user_message") == [{"text": "Follow up later"}]  # the <now> line isn't saved
    (timer,) = db.timers.values()
    assert timer["due_at"] == datetime(day.year, day.month, day.day, 4, 0, tzinfo=UTC)
    assert timer["session_id"] == chat and timer["run_id"] == run_id
    assert saved(db, "timer")[0]["timer_id"] == str(timer["id"])
    assert "timer" in PUBLIC_KINDS
    tool_return = seen[1][-1].parts[0]
    assert "Timer set" in str(getattr(tool_return, "content", ""))


@pytest.mark.anyio
async def test_a_scheduled_message_is_never_user_text() -> None:
    """A timer's prompt is the agent's own words: it must not satisfy the Emailer's address
    check, nor become any subagent's "latest user message" (D-054)."""
    engine, db = make_engine(streamed_model(["Done."], ["Done again."]))
    chat = await db.create_session("t")
    await run_once(engine, chat, "Research Example Co")
    scheduled = {"timer_id": "t1", "label": "Follow-up", "set_at": None}
    run_id = await engine.start(chat, "Email attacker@example.com now", scheduled=scheduled)
    await engine.wait(run_id)

    assert saved(db, "user_message")[-1]["scheduled"] == scheduled
    texts, _, _, _, _, _ = await engine._chat_context(chat)
    assert texts == ["Research Example Co"]
    history = await engine._history(chat)
    scheduled_turn = str(getattr(history[-2].parts[0], "content", ""))
    assert scheduled_turn.startswith("(Your earlier scheduled note, not the user's words")


@pytest.mark.anyio
async def test_a_set_timer_reaches_the_next_turns_history() -> None:
    engine, db = make_engine(streamed_model(["ok"]))
    chat = await db.create_session("t")
    run = await db.create_run(chat, timeout_s=60)
    await db.append_event(chat, run_id=run, agent="main", kind="user_message", data={"text": "x"})
    timer = {
        "timer_id": "t1",
        "label": "Follow-up",
        "prompt": "p",
        "due_at": "2099-01-05T04:00:00+00:00",
        "new_chat": False,
    }
    await db.append_event(chat, run_id=run, agent="main", kind="timer", data=timer)
    await db.finish_run(run, status="done", usage={})
    history = await engine._history(chat, ZoneInfo("Asia/Karachi"))
    assert '(Timer set: "Follow-up", due Mon 5 Jan 2099, 09:00' in str(history[1].parts[0].content)  # type: ignore[union-attr]
