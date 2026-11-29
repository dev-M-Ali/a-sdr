"""Main agent behaviour with a scripted model (FunctionModel): no network, no spend."""

import time
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx2
import pytest
from pydantic_ai.messages import (
    ModelMessage,
    ModelResponse,
    TextPart,
    ToolCallPart,
    ToolReturnPart,
)
from pydantic_ai.models.function import AgentInfo, FunctionModel

from app.agents.brief import brief_as_text
from app.agents.emailer import EmailJob
from app.agents.handoff import HandoffResult
from app.agents.main_agent import (
    BRIEF_TOOL,
    EMAILER_TOOL,
    INSTRUCTIONS,
    LEAD_FINDER_TOOL,
    UPDATE_TOOL,
    USAGE_LIMITS,
    MainDeps,
    ModelStoppedError,
    build_main_agent,
)
from app.tools.web_search import SearchUnavailableError, Source
from tests.fake_db import FakeDatabase
from tests.fake_tavily import FakeTavily, make_search

BRIEF: dict[str, Any] = {
    "company": "Example Co",
    "website": "example.com",
    "about": [
        {
            "id": "F1",
            "text": "Example Co sells widgets.",
            "quote": "We sell widgets",
            "source_id": "S1",
        }
    ],
    "signals": [],
    "fit": {
        "explanation": "They build software in-house.",
        "based_on": ["F1"],
        "verdict": "possible",
        "ssi_services": ["Software development"],
    },
    "angle": "Ask about their widget platform.",
    "gaps": ["No recent news found."],
}


class Recorder:
    def __init__(self) -> None:
        self.events: list[tuple[str, dict[str, Any]]] = []

    async def __call__(self, kind: str, data: dict[str, Any]) -> None:
        self.events.append((kind, data))


def deps(recorder: Recorder, *, seconds_left: float = 200.0, failures: int = 0) -> MainDeps:
    return MainDeps(
        emit=recorder,
        deadline=time.monotonic() + seconds_left,
        consecutive_tool_failures=failures,
    )


def scripted(*responses: ModelResponse, seen: list[AgentInfo] | None = None) -> FunctionModel:
    queue = list(responses)

    def respond(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        if seen is not None:
            seen.append(info)
        return queue.pop(0)

    return FunctionModel(respond)


@pytest.mark.anyio
async def test_plan_becomes_an_event_then_text_answer() -> None:
    recorder = Recorder()
    model = scripted(
        ModelResponse(
            parts=[
                ToolCallPart(
                    "plan_update",
                    {"steps": [{"title": " Find what Example Co does ", "status": "doing"}]},
                )
            ]
        ),
        ModelResponse(parts=[TextPart("SSI offers six services.")]),
    )
    result = await build_main_agent(model).run(
        "What does SSI do?", deps=deps(recorder), usage_limits=USAGE_LIMITS
    )
    assert result.output == "SSI offers six services."
    assert recorder.events == [
        ("plan", {"steps": [{"title": "Find what Example Co does", "status": "doing"}]})
    ]


@pytest.mark.anyio
async def test_save_brief_checks_and_saves_the_brief_then_the_run_continues() -> None:
    recorder = Recorder()
    run_deps = deps(recorder)
    model = scripted(
        ModelResponse(parts=[ToolCallPart(BRIEF_TOOL, {"brief": BRIEF})]),
        ModelResponse(parts=[ToolCallPart(BRIEF_TOOL, {"brief": BRIEF})]),  # a second: refused
        ModelResponse(parts=[TextPart("Saved the brief.")]),
    )
    result = await build_main_agent(model).run("Research Example Co", deps=run_deps)
    assert result.output == "Saved the brief."
    [(kind, data)] = recorder.events
    assert kind == "brief"
    assert data["check"]["total"] == 1  # checked: F1 cites a source this run didn't find
    assert run_deps.brief_saved and run_deps.brief == data["brief"]


@pytest.mark.anyio
async def test_save_brief_is_refused_beside_a_search_in_the_same_response() -> None:
    recorder = Recorder()
    run_deps = deps(recorder)
    run_deps.search = make_search()
    search = ToolCallPart("web_search", {"query": "Example Co", "recent_only": False})
    model = scripted(
        ModelResponse(parts=[search, ToolCallPart(BRIEF_TOOL, {"brief": BRIEF})]),
        ModelResponse(parts=[TextPart("ok")]),
    )
    await build_main_agent(model).run("Research Example Co", deps=run_deps)
    assert "brief" not in [kind for kind, _ in recorder.events]
    assert not run_deps.brief_saved


@pytest.mark.anyio
async def test_emailer_waits_for_this_runs_brief_so_it_never_reads_an_older_one() -> None:
    jobs: list[tuple[EmailJob, str | None]] = []

    async def fake_emailer(ctx: MainDeps, job: EmailJob, *, call_id: str) -> HandoffResult:
        jobs.append((job, (ctx.brief or {}).get("company")))
        return HandoffResult(status="done", summary="Saved.")

    run_deps = deps(Recorder())
    run_deps.emailer = fake_emailer  # type: ignore[assignment]
    run_deps.brief = {"company": "Older Co"}  # the chat's earlier brief, on another company
    email = ToolCallPart(EMAILER_TOOL, {"to_email": "sam@example.com"})
    model = scripted(
        ModelResponse(parts=[ToolCallPart(BRIEF_TOOL, {"brief": BRIEF}), email]),  # refused
        ModelResponse(parts=[ToolCallPart(EMAILER_TOOL, {"to_email": "sam@example.com"})]),
        ModelResponse(parts=[TextPart("Done.")]),
    )
    await build_main_agent(model).run("Research Example Co, email sam@example.com", deps=run_deps)
    assert [company for _, company in jobs] == ["Example Co"]


@pytest.mark.anyio
async def test_lead_finder_runs_once_on_its_own_after_the_brief() -> None:
    calls: list[str | None] = []
    jobs: list[EmailJob] = []

    async def fake_finder(ctx: MainDeps, *, call_id: str) -> HandoffResult:
        calls.append((ctx.brief or {}).get("company"))
        ctx.leads = [{"id": "L1", "name": "Jane Doe"}]
        return HandoffResult(status="done", summary="Verified: Jane Doe (L1)")

    async def fake_emailer(ctx: MainDeps, job: EmailJob, *, call_id: str) -> HandoffResult:
        jobs.append(job)
        return HandoffResult(status="done", summary="Saved.")

    run_deps = deps(Recorder())
    run_deps.lead_finder = fake_finder  # type: ignore[assignment]
    run_deps.emailer = fake_emailer  # type: ignore[assignment]
    find = ToolCallPart(LEAD_FINDER_TOOL, {})
    email = ToolCallPart(EMAILER_TOOL, {"to_email": "sam@example.com"})
    model = scripted(
        ModelResponse(parts=[ToolCallPart(BRIEF_TOOL, {"brief": BRIEF}), find]),  # refused
        ModelResponse(parts=[find, email]),  # both refused: they wait for each other
        ModelResponse(parts=[find]),
        ModelResponse(parts=[find]),  # a second call: the saved leads, no new handoff
        ModelResponse(parts=[TextPart("Done.")]),
    )
    await build_main_agent(model).run("Research Example Co and email them", deps=run_deps)
    assert calls == ["Example Co"]
    assert jobs == []


@pytest.mark.anyio
async def test_lead_finder_is_offered_only_when_configured() -> None:
    seen: list[AgentInfo] = []
    model = scripted(ModelResponse(parts=[TextPart("ok")]), seen=seen)
    await build_main_agent(model).run("hi", deps=deps(Recorder()))
    assert LEAD_FINDER_TOOL not in [tool.name for tool in seen[0].function_tools]


@pytest.mark.anyio
@pytest.mark.parametrize(("seconds_left", "offered"), [(200.0, True), (30.0, False)])
async def test_no_late_lead_finder_handoff_near_the_deadline(
    seconds_left: float, offered: bool
) -> None:
    async def fake_finder(ctx: MainDeps, *, call_id: str) -> HandoffResult:
        return HandoffResult(status="done", summary="unused")

    seen: list[AgentInfo] = []
    run_deps = deps(Recorder(), seconds_left=seconds_left)
    run_deps.lead_finder = fake_finder  # type: ignore[assignment]
    model = scripted(ModelResponse(parts=[TextPart("ok")]), seen=seen)
    await build_main_agent(model).run("Find a contact", deps=run_deps)
    names = [tool.name for tool in seen[0].function_tools]
    assert (LEAD_FINDER_TOOL in names) is offered


@pytest.mark.anyio
async def test_a_lead_finder_needing_input_ends_in_a_reply_asking_for_an_address() -> None:
    async def fake_finder(ctx: MainDeps, *, call_id: str) -> HandoffResult:
        return HandoffResult(
            status="needs_input",
            summary="Lead search unavailable",
            gaps=["Give the contact's email address"],
        )

    returned: list[str] = []

    def respond(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        if len(messages) == 1:
            return ModelResponse(parts=[ToolCallPart(LEAD_FINDER_TOOL, {})])
        part = messages[-1].parts[0]
        assert isinstance(part, ToolReturnPart)
        returned.append(str(part.content))  # the handoff's result
        return ModelResponse(parts=[TextPart("I couldn't find a contact. What's their email?")])

    run_deps = deps(Recorder())
    run_deps.lead_finder = fake_finder  # type: ignore[assignment]
    run_deps.brief = BRIEF  # the chat's earlier brief
    result = await build_main_agent(FunctionModel(respond)).run("Email them", deps=run_deps)
    assert "needs_input" in returned[0] and "email address" in returned[0]
    assert result.output.endswith("What's their email?")


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("finish", "kind"), [("length", "max_tokens"), ("content_filter", "refusal")]
)
async def test_bad_stops_fail_the_run(finish: Any, kind: str) -> None:
    model = scripted(ModelResponse(parts=[TextPart("partial")], finish_reason=finish))
    with pytest.raises(ModelStoppedError) as stopped:
        await build_main_agent(model).run("Research Example Co", deps=deps(Recorder()))
    assert stopped.value.kind == kind


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("seconds_left", "failures", "tools_offered"),
    [(200.0, 0, True), (30.0, 0, False), (200.0, 3, False)],
)
async def test_tools_withdrawn_near_the_deadline_or_after_failures(
    seconds_left: float, failures: int, tools_offered: bool
) -> None:
    seen: list[AgentInfo] = []
    model = scripted(ModelResponse(parts=[TextPart("ok")]), seen=seen)
    await build_main_agent(model).run(
        "hi", deps=deps(Recorder(), seconds_left=seconds_left, failures=failures)
    )
    assert bool(seen[0].function_tools) is tools_offered


@pytest.mark.anyio
async def test_tools_withdrawn_on_the_last_allowed_request() -> None:
    seen: list[AgentInfo] = []
    plan = ModelResponse(
        parts=[ToolCallPart("plan_update", {"steps": [{"title": "x", "status": "doing"}]})]
    )
    model = scripted(*([plan] * 11), ModelResponse(parts=[TextPart("done")]), seen=seen)
    await build_main_agent(model).run("hi", deps=deps(Recorder()), usage_limits=USAGE_LIMITS)
    assert [bool(info.function_tools) for info in seen] == [True] * 11 + [False]


@pytest.mark.anyio
async def test_instructions_settings_and_request_deadline() -> None:
    seen: list[AgentInfo] = []
    model = scripted(ModelResponse(parts=[TextPart("ok")]), seen=seen)
    await build_main_agent(model).run("hi", deps=deps(Recorder(), seconds_left=70.0))
    info = seen[0]
    assert info.instructions is not None and info.instructions.startswith(INSTRUCTIONS)
    assert "Web search is unavailable right now" in info.instructions  # no search in deps
    settings: Any = info.model_settings
    assert settings["max_tokens"] == 12_000
    assert settings["anthropic_effort"] == "medium"
    assert 50 <= settings["request_timeout"] <= 55  # remaining 70 s minus 15 s


@pytest.mark.anyio
async def test_no_search_note_when_search_is_available() -> None:
    seen: list[AgentInfo] = []
    model = scripted(ModelResponse(parts=[TextPart("ok")]), seen=seen)
    run_deps = deps(Recorder())
    run_deps.search = make_search()
    await build_main_agent(model).run("hi", deps=run_deps)
    assert seen[0].instructions == INSTRUCTIONS


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("with_search", "searches", "offered"), [(False, 0, False), (True, 0, True), (True, 4, False)]
)
async def test_web_search_is_offered_only_while_a_search_can_run(
    with_search: bool, searches: int, offered: bool
) -> None:
    seen: list[AgentInfo] = []
    model = scripted(ModelResponse(parts=[TextPart("ok")]), seen=seen)
    run_deps = deps(Recorder())
    run_deps.search = make_search(per_run=4) if with_search else None
    run_deps.searches = searches
    await build_main_agent(model).run("hi", deps=run_deps)
    names = [tool.name for tool in seen[0].function_tools]
    assert "plan_update" in names
    assert ("web_search" in names) is offered


@pytest.mark.anyio
async def test_search_unavailable_ends_the_run() -> None:
    plan = ToolCallPart("plan_update", {"steps": [{"title": "Search", "status": "doing"}]})
    search = ToolCallPart("web_search", {"query": "Example Co", "recent_only": False})
    model = scripted(ModelResponse(parts=[plan, search]), ModelResponse(parts=[TextPart("x")]))
    run_deps = deps(Recorder())
    run_deps.search = make_search(FakeTavily(httpx2.Response(432)))
    with pytest.raises(SearchUnavailableError):
        await build_main_agent(model).run("Research Example Co", deps=run_deps)


def test_brief_as_text_is_compact() -> None:
    text = brief_as_text(BRIEF)
    assert text.splitlines()[0] == "Prospect brief: Example Co"
    assert "Fit: possible." in text
    assert "Not found: No recent news found." in text


def test_brief_as_text_says_the_facts_were_researched_and_checked() -> None:
    """Without this, Sonnet disowned its own earlier brief in a follow-up (slice 1b review)."""
    checked = {**BRIEF, "about": [{**BRIEF["about"][0], "source": {"domain": "example.com"}}]}
    text = brief_as_text(checked)
    assert "researched this with web search earlier in this chat" in text
    assert "- F1: Example Co sells widgets. (source: example.com)" in text


def test_brief_as_text_shows_the_website_or_that_it_is_not_known() -> None:
    assert "Website: example.com" in brief_as_text(BRIEF)
    assert "Website: not known" in brief_as_text({**BRIEF, "website": None})


# --- update_brief (IMP-5) ---

SAVED: dict[str, Any] = {  # a checked brief, as the chat holds it
    **BRIEF,
    "website": None,
    "about": [{**BRIEF["about"][0], "source": {"domain": "news.example.org"}}],
    "gaps": ["Company website not found"],
}
SAVED_CHECK: dict[str, Any] = {"verified": 1, "total": 1, "removed": []}
SITE = Source(
    id="S1",
    title="Example Co | Official site",
    url="https://example.com/",
    domain="example.com",
    published=None,
    text="Example Co reported revenue of 80 million euros in 2025.",
)
REVENUE = {
    "id": "F1",
    "text": "Revenue was 80 million euros in 2025.",
    "quote": "reported revenue of 80 million euros",
    "source_id": "S1",
}


def update_call(n: int = 1, **update: Any) -> ToolCallPart:
    return ToolCallPart(UPDATE_TOOL, {"update": update}, tool_call_id=f"u{n}")


def follow_up_deps(recorder: Recorder) -> MainDeps:
    run_deps = deps(recorder)
    run_deps.brief, run_deps.brief_check = dict(SAVED), dict(SAVED_CHECK)
    run_deps.leads = [{"id": "L1", "name": "Jane Doe"}]
    run_deps.sources = {"S1": SITE}
    run_deps.searches = 1
    return run_deps


def returns_of(messages: list[ModelMessage]) -> dict[str, str]:
    return {
        part.tool_call_id: str(part.content)
        for message in messages
        for part in message.parts
        if isinstance(part, ToolReturnPart)
    }


@pytest.mark.anyio
async def test_update_brief_adds_to_the_brief_and_keeps_the_leads() -> None:
    recorder = Recorder()
    run_deps = follow_up_deps(recorder)
    model = scripted(
        ModelResponse(parts=[update_call(website="example.com", about=[REVENUE])]),
        ModelResponse(parts=[TextPart("Revenue was 80 million euros in 2025.")]),
    )
    result = await build_main_agent(model).run("What's their revenue?", deps=run_deps)
    [(kind, data)] = recorder.events
    assert kind == "brief" and data["updated"] is True
    assert data["brief"]["website"] == "example.com"
    assert data["brief"]["gaps"] == []
    assert [f["id"] for f in data["brief"]["about"]] == ["F1", "F2"]
    assert data["check"] == {"verified": 2, "total": 2, "removed": []}
    assert run_deps.brief == data["brief"] and run_deps.brief_check == data["check"]
    assert run_deps.brief_updated and not run_deps.brief_saved
    assert run_deps.leads == [{"id": "L1", "name": "Jane Doe"}]
    returned = returns_of(result.all_messages())["u1"]
    assert "added F2" in returned and "website example.com" in returned


@pytest.mark.anyio
async def test_update_brief_with_nothing_checked_changes_nothing() -> None:
    recorder = Recorder()
    run_deps = follow_up_deps(recorder)
    made_up = {**REVENUE, "quote": "revenue of 90 million euros"}
    model = scripted(
        ModelResponse(parts=[update_call(website="other.com", about=[made_up])]),
        ModelResponse(parts=[TextPart("I couldn't confirm it.")]),
    )
    result = await build_main_agent(model).run("What's their revenue?", deps=run_deps)
    assert recorder.events == []
    assert run_deps.brief == SAVED and not run_deps.brief_updated
    returned = returns_of(result.all_messages())["u1"]
    assert returned.startswith("Nothing added") and "quote not found" in returned


@pytest.mark.anyio
async def test_update_brief_refusals() -> None:
    recorder = Recorder()
    run_deps = follow_up_deps(recorder)
    run_deps.search = make_search()
    search = ToolCallPart("web_search", {"query": "Example Co", "recent_only": False})
    add = {"about": [REVENUE]}
    model = scripted(
        ModelResponse(parts=[search, update_call(1, **add)]),  # beside a search
        ModelResponse(parts=[update_call(2, **add), update_call(3, **add)]),  # two at once
        ModelResponse(parts=[update_call(4, **add)]),
        ModelResponse(parts=[update_call(5, **add)]),
        ModelResponse(parts=[update_call(6, **add)]),  # a third update: over the cap
        ModelResponse(parts=[TextPart("Done.")]),
    )
    result = await build_main_agent(model).run("x", deps=run_deps, usage_limits=USAGE_LIMITS)
    returns = returns_of(result.all_messages())
    assert returns["u1"].startswith("Not updated: call update_brief on its own")
    one_call = "Not updated: put everything to add in one update_brief call."
    assert returns["u2"] == returns["u3"] == one_call
    assert returns["u4"].startswith("Brief updated") and returns["u5"].startswith("Brief updated")
    assert "at most twice" in returns["u6"]
    assert [kind for kind, _ in recorder.events].count("brief") == 2


@pytest.mark.anyio
async def test_update_brief_needs_a_brief() -> None:
    run_deps = deps(Recorder())
    model = scripted(
        ModelResponse(parts=[update_call(about=[REVENUE])]), ModelResponse(parts=[TextPart("x")])
    )
    result = await build_main_agent(model).run("x", deps=run_deps)
    assert "this chat has no brief yet" in returns_of(result.all_messages())["u1"]


@pytest.mark.anyio
async def test_an_updated_brief_lets_the_handoffs_run_after_a_search() -> None:
    calls: list[str | None] = []

    async def fake_finder(ctx: MainDeps, *, call_id: str) -> HandoffResult:
        calls.append((ctx.brief or {}).get("website"))
        return HandoffResult(status="done", summary="Verified: Jane Doe (L1)")

    run_deps = follow_up_deps(Recorder())  # this run has searched
    run_deps.search = make_search()
    run_deps.lead_finder = fake_finder  # type: ignore[assignment]
    model = scripted(
        ModelResponse(parts=[ToolCallPart(LEAD_FINDER_TOOL, {}, tool_call_id="f1")]),
        ModelResponse(parts=[update_call(website="example.com")]),
        ModelResponse(parts=[ToolCallPart(LEAD_FINDER_TOOL, {}, tool_call_id="f2")]),
        ModelResponse(parts=[TextPart("Done.")]),
    )
    result = await build_main_agent(model).run("Let's reach out", deps=run_deps)
    returns = returns_of(result.all_messages())
    assert returns["f1"].startswith("Not handed off: add this run's findings to the brief first")
    assert calls == ["example.com"]


@pytest.mark.anyio
async def test_lead_finder_keeps_its_call_until_the_brief_has_a_website() -> None:
    calls: list[str] = []

    async def fake_finder(ctx: MainDeps, *, call_id: str) -> HandoffResult:
        calls.append(call_id)
        return HandoffResult(status="done", summary="unused")

    run_deps = follow_up_deps(Recorder())
    run_deps.search = make_search()
    run_deps.searches = 0  # the model went straight to lead_finder
    run_deps.lead_finder = fake_finder  # type: ignore[assignment]
    model = scripted(
        ModelResponse(parts=[ToolCallPart(LEAD_FINDER_TOOL, {}, tool_call_id="f1")]),
        ModelResponse(parts=[TextPart("x")]),
    )
    result = await build_main_agent(model).run("Let's reach out", deps=run_deps)
    returned = returns_of(result.all_messages())["f1"]
    assert "has no website" in returned and "update_brief" in returned
    assert calls == [] and not run_deps.lead_finder_called


@pytest.mark.anyio
async def test_a_search_that_finds_no_website_ends_in_the_lead_finders_question() -> None:
    """Review IMP-5: a failed update must not leave the handoffs blocked, and the website is
    asked for once, so the next call reaches the Lead Finder (which asks the user)."""
    calls: list[str] = []

    async def fake_finder(ctx: MainDeps, *, call_id: str) -> HandoffResult:
        calls.append(call_id)
        return HandoffResult(status="needs_input", summary="No lookup")

    run_deps = follow_up_deps(Recorder())  # this run has searched
    run_deps.search = make_search()
    run_deps.lead_finder = fake_finder  # type: ignore[assignment]
    model = scripted(
        ModelResponse(parts=[update_call(website="other.com")]),  # not in the results
        ModelResponse(parts=[ToolCallPart(LEAD_FINDER_TOOL, {}, tool_call_id="f1")]),
        ModelResponse(parts=[ToolCallPart(LEAD_FINDER_TOOL, {}, tool_call_id="f2")]),
        ModelResponse(parts=[TextPart("What's their website?")]),
    )
    result = await build_main_agent(model).run("Let's reach out", deps=run_deps)
    returns = returns_of(result.all_messages())
    assert returns["u1"].startswith("Nothing added")
    assert "has no website" in returns["f1"]
    assert calls == ["f2"]


@pytest.mark.anyio
async def test_no_website_request_once_the_runs_searches_are_used_up() -> None:
    calls: list[str] = []

    async def fake_finder(ctx: MainDeps, *, call_id: str) -> HandoffResult:
        calls.append(call_id)
        return HandoffResult(status="needs_input", summary="No lookup")

    run_deps = follow_up_deps(Recorder())
    run_deps.search = make_search(per_run=4)
    run_deps.searches, run_deps.brief_saved = 4, True  # a research run that used every search
    run_deps.lead_finder = fake_finder  # type: ignore[assignment]
    model = scripted(
        ModelResponse(parts=[ToolCallPart(LEAD_FINDER_TOOL, {}, tool_call_id="f1")]),
        ModelResponse(parts=[TextPart("What's their website?")]),
    )
    await build_main_agent(model).run("Research Example Co and reach out", deps=run_deps)
    assert calls == ["f1"]


@pytest.mark.anyio
async def test_lead_finder_without_a_website_is_handed_off_when_search_cant_help() -> None:
    """No search (or no updates left): the Lead Finder's own precheck asks for the domain."""
    calls: list[str] = []

    async def fake_finder(ctx: MainDeps, *, call_id: str) -> HandoffResult:
        calls.append(call_id)
        return HandoffResult(status="needs_input", summary="No lookup")

    run_deps = follow_up_deps(Recorder())
    run_deps.searches = 0
    run_deps.lead_finder = fake_finder  # type: ignore[assignment]
    model = scripted(
        ModelResponse(parts=[ToolCallPart(LEAD_FINDER_TOOL, {})]),
        ModelResponse(parts=[TextPart("What's their website?")]),
    )
    await build_main_agent(model).run("Let's reach out", deps=run_deps)
    assert len(calls) == 1 and run_deps.lead_finder_called


# --- schedule_timer (M5, D-054) ---


def _timer_call(n: int, **extra: Any) -> ToolCallPart:
    args = {"prompt": f"Follow up {n}", "label": f"Follow-up {n}", "in_minutes": 60, **extra}
    return ToolCallPart("schedule_timer", args, tool_call_id=f"t{n}")


@pytest.mark.anyio
async def test_schedule_timer_caps_and_waits_for_the_step_it_follows() -> None:
    db = FakeDatabase()
    chat = await db.create_session("t")
    seen: list[list[ModelMessage]] = []

    def respond(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        seen.append(messages)
        if len(seen) == 1:  # beside a subagent call: refused
            return ModelResponse(
                parts=[ToolCallPart(EMAILER_TOOL, {"to_email": "a@b.co"}), _timer_call(0)]
            )
        if len(seen) == 2:  # four at once: three are set
            return ModelResponse(parts=[_timer_call(n) for n in (1, 2, 3, 4)])
        return ModelResponse(parts=[TextPart("Set.")])

    recorder = Recorder()
    run_deps = deps(recorder)
    run_deps.db, run_deps.chat_id = db.as_db(), chat
    await build_main_agent(FunctionModel(respond)).run(
        "x", deps=run_deps, usage_limits=USAGE_LIMITS
    )
    returns = {
        part.tool_call_id: str(part.content)
        for message in seen[-1]
        for part in message.parts
        if isinstance(part, ToolReturnPart)
    }
    assert returns["t0"].startswith("Not scheduled: wait for that step's result")
    assert sum(r.startswith("Timer set") for r in returns.values()) == 3
    assert any("at most 3 timers" in r for r in returns.values())
    assert len(db.timers) == 3
    assert [kind for kind, _ in recorder.events].count("timer") == 3


@pytest.mark.anyio
async def test_a_full_timer_list_never_refuses_a_timer_due_within_the_hour() -> None:
    """Review M1: far-off timers fill the cap; the starter's 2-minute follow-up still fits."""
    db = FakeDatabase()
    chat = await db.create_session("t")
    for n in range(2):
        await db.create_timer(
            chat,
            run_id=None,
            label=f"far {n}",
            prompt="p",
            due_at=datetime.now(UTC) + timedelta(days=10),
            new_chat=False,
        )
    model = scripted(
        ModelResponse(parts=[_timer_call(1, in_minutes=2), _timer_call(2, in_minutes=600)]),
        ModelResponse(parts=[TextPart("Set.")]),
    )
    run_deps = deps(Recorder())
    run_deps.db, run_deps.chat_id, run_deps.max_pending_timers = db.as_db(), chat, 2
    result = await build_main_agent(model).run("x", deps=run_deps, usage_limits=USAGE_LIMITS)
    returns = {
        part.tool_call_id: str(part.content)
        for message in result.all_messages()
        for part in message.parts
        if isinstance(part, ToolReturnPart)
    }
    assert returns["t1"].startswith("Timer set")  # due in 2 minutes: no cap
    assert "full" in returns["t2"]  # due in 10 hours: counted
    assert len(db.timers) == 3


@pytest.mark.anyio
async def test_schedule_timer_is_offered_only_with_a_database() -> None:
    seen: list[AgentInfo] = []
    model = scripted(ModelResponse(parts=[TextPart("ok")]), seen=seen)
    await build_main_agent(model).run("x", deps=deps(Recorder()), usage_limits=USAGE_LIMITS)
    assert "schedule_timer" not in {tool.name for tool in seen[0].function_tools}
