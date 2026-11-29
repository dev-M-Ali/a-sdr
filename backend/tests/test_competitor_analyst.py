"""The Competitor Analyst with a scripted model (FunctionModel), Tavily stubbed: no spend."""

import time
from dataclasses import dataclass, field
from typing import Any

import httpx2
import pytest
from pydantic_ai.messages import (
    ModelMessage,
    ModelRequest,
    ModelResponse,
    RetryPromptPart,
    TextPart,
    ToolCallPart,
    ToolReturnPart,
)
from pydantic_ai.models.function import AgentInfo, FunctionModel

from app.agents.competitor_analyst import CompetitorAnalyst, kept_rivals
from app.agents.handoff import HandoffResult, Handoffs
from app.agents.main_agent import (
    ANALYST_TOOL,
    BRIEF_TOOL,
    EMAILER_TOOL,
    MainDeps,
    build_main_agent,
)
from app.tools.web_search import Source, WebSearch
from tests.fake_tavily import FakeTavily, found, make_search, result

BRIEF: dict[str, Any] = {
    "company": "Gymshark",
    "website": "gymshark.com",
    "about": [{"id": "F1", "text": "Gymshark sells fitness apparel online."}],
    "signals": [],
    "fit": {"verdict": "possible", "ssi_services": ["Software development"]},
}
LISTICLE = result(
    1,
    url="https://www.clutch.co/retail",
    title="Top retail software firms",
    content="Endava builds commerce platforms for retailers across Europe. "
    "Globant opened a new studio in Madrid this year.",
)
ENDAVA: dict[str, Any] = {
    "name": "Endava",
    "website": "endava.com",
    "facts": [
        {
            "id": "C1",
            "text": "Builds commerce platforms for retailers.",
            "quote": "Endava builds commerce platforms for retailers",
            "source_id": "S1",
        }
    ],
}
GLOBANT: dict[str, Any] = {
    "name": "Globant",
    "website": None,
    "facts": [
        {
            "id": "C2",
            "text": "Opened a studio in Madrid.",
            "quote": "Globant opened a new studio in Madrid",
            "source_id": "S1",
        }
    ],
}
WIN = {
    "id": "W1",
    "text": "SSI's Smart Pods add a dedicated team beside yours.",
    "ssi_basis": ["P3"],
}


@dataclass
class Ctx:
    """The run state the analyst reads (the main agent's MainDeps provides it)."""

    search: WebSearch | None
    brief: dict[str, Any] | None = field(default_factory=lambda: dict(BRIEF))
    user_texts: list[str] = field(default_factory=lambda: ["Who competes with us for Gymshark?"])
    handoffs: Handoffs = field(default_factory=lambda: Handoffs(max_calls=6, max_gap_rounds=2))
    sources: dict[str, Source] = field(default_factory=dict)
    battlecard: dict[str, Any] | None = None
    analyst_searches: int = 0
    events: list[tuple[str, dict[str, Any]]] = field(default_factory=list)

    async def emit(self, kind: str, data: dict[str, Any]) -> dict[str, Any]:
        self.events.append((kind, data))
        return {"id": len(self.events), "type": kind, **data}

    def remaining(self) -> float:
        return 200.0

    def kinds(self) -> list[str]:
        return [kind for kind, _ in self.events]

    def of(self, kind: str) -> list[dict[str, Any]]:
        return [data for k, data in self.events if k == kind]

    @property
    def latest_user_text(self) -> str:
        return self.user_texts[-1] if self.user_texts else ""


def script(
    *steps: tuple[str, dict[str, Any]],
    retries: list[str] | None = None,
    offered: list[list[str]] | None = None,
) -> FunctionModel:
    queue = list(steps)

    def respond(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        if offered is not None:
            offered.append([tool.name for tool in info.function_tools])
        last = messages[-1]
        if retries is not None and isinstance(last, ModelRequest):
            retries.extend(
                str(p.content)
                for p in last.parts
                if isinstance(p, RetryPromptPart | ToolReturnPart)
                and "couldn't accept" in str(p.content)
            )
        tool, args = queue.pop(0)
        return ModelResponse(parts=[ToolCallPart(tool, args)])

    return FunctionModel(respond)


def search(query: str) -> tuple[str, dict[str, Any]]:
    return ("search_web", {"query": query})


def battlecard(
    *rivals: dict[str, Any], gaps: list[str] | None = None
) -> tuple[str, dict[str, Any]]:
    return (
        "return_battlecard",
        {"competitors": list(rivals), "win_points": [WIN], "gaps": gaps or []},
    )


@pytest.mark.anyio
async def test_a_checked_battlecard_is_saved_as_a_competitors_event() -> None:
    ctx = Ctx(search=make_search(FakeTavily(found(LISTICLE))))
    offered: list[list[str]] = []
    model = script(
        search("retail software outsourcing firms"),
        battlecard(ENDAVA, GLOBANT),
        offered=offered,
    )
    outcome = await CompetitorAnalyst(model, searches_per_run=1)(ctx, [], call_id="h1")

    assert outcome.status == "done"
    assert outcome.summary.startswith("Compared SSI with Endava and Globant: 2 of 2 facts")
    assert ctx.kinds() == [
        "handoff_started",
        "tool_started",
        "tool_finished",
        "competitors",
        "handoff_finished",
    ]
    assert all(data["agent"] == "competitor_analyst" for data in ctx.of("tool_started"))
    assert ctx.of("tool_started")[0]["tool"] == "web_search"  # counted by the daily cap
    # Its own cap per run: after one search the tool is no longer offered.
    assert offered == [["search_web"], []]
    assert ctx.analyst_searches == 1
    card = ctx.of("competitors")[0]
    assert card["prospect"] == "Gymshark"
    assert [c["name"] for c in card["competitors"]] == ["Endava", "Globant"]
    assert card["check"]["verified"] == 2
    assert card["win_points"][0]["id"] == "W1"
    assert ctx.battlecard is not None and ctx.battlecard["win_points"] == card["win_points"]
    assert outcome.ref == ctx.kinds().index("competitors") + 1


@pytest.mark.anyio
async def test_a_second_call_in_the_run_shares_the_search_allowance() -> None:
    # Independent review (M4-T8): each call used to get a fresh allowance.
    ctx = Ctx(search=make_search(FakeTavily(found(LISTICLE))), analyst_searches=1)
    offered: list[list[str]] = []
    model = script(battlecard(ENDAVA), offered=offered)
    await CompetitorAnalyst(model, searches_per_run=1)(ctx, [], call_id="h2")
    assert offered and all(tools == [] for tools in offered)  # never offered search


@pytest.mark.anyio
async def test_a_named_rival_left_out_goes_back_to_the_model() -> None:
    ctx = Ctx(
        search=make_search(FakeTavily(found(LISTICLE))),
        user_texts=["Compare us with Globant for Gymshark"],
    )
    retries: list[str] = []
    model = script(
        search("Globant retail"),
        battlecard(ENDAVA),
        battlecard(ENDAVA, GLOBANT),
        retries=retries,
    )
    outcome = await CompetitorAnalyst(model)(ctx, ["Globant"], call_id="h1")
    assert outcome.status == "done"
    assert len(retries) == 1 and "Globant" in retries[0]
    named = {c["name"]: c["origin"] for c in ctx.of("competitors")[0]["competitors"]}
    assert named == {"Endava": "found", "Globant": "named"}


@pytest.mark.anyio
async def test_nothing_verified_after_the_retries_saves_nothing() -> None:
    ctx = Ctx(search=make_search(FakeTavily(found(LISTICLE))))
    misquote = dict(ENDAVA, facts=[dict(ENDAVA["facts"][0], quote="Endava builds banks")])
    model = script(search("q"), *([battlecard(misquote)] * 3))
    outcome = await CompetitorAnalyst(model)(ctx, [], call_id="h1")
    assert outcome.status == "needs_input"
    assert "competitors" not in ctx.kinds() and ctx.battlecard is None


@pytest.mark.anyio
async def test_no_brief_or_too_little_evidence_needs_input_without_a_model_call() -> None:
    def never(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        raise AssertionError("the model must not run")

    analyst = CompetitorAnalyst(FunctionModel(never))
    no_brief = Ctx(search=make_search(), brief=None)
    assert (await analyst(no_brief, [], call_id="h1")).status == "needs_input"
    thin = Ctx(search=make_search(), brief=dict(BRIEF, fit={"verdict": "insufficient_evidence"}))
    outcome = await analyst(thin, [], call_id="h2")
    assert outcome.status == "needs_input" and "too little" in outcome.summary


@pytest.mark.anyio
async def test_a_search_outage_fails_the_handoff_and_stops_the_main_agents_searches() -> None:
    ctx = Ctx(search=make_search(FakeTavily(httpx2.Response(401))))
    outcome = await CompetitorAnalyst(script(search("q")))(ctx, [], call_id="h1")
    assert outcome.status == "failed" and "unavailable" in outcome.summary
    assert ctx.search is None


@pytest.mark.anyio
async def test_hitting_the_request_limit_needs_input() -> None:
    ctx = Ctx(search=make_search(FakeTavily(found(LISTICLE))))
    model = script(*([search("q")] * 9))
    outcome = await CompetitorAnalyst(model, searches_per_run=20)(ctx, [], call_id="h1")
    assert outcome.status == "needs_input"


def test_rivals_are_kept_only_when_the_user_wrote_them() -> None:
    texts = ["Compare us with EPAM and Endava for Formlabs"]
    kept, dropped = kept_rivals(["EPAM Systems", "Endava", "Accenture"], texts)
    assert kept == ["EPAM Systems", "Endava"] and dropped == ["Accenture"]
    kept, dropped = kept_rivals(["A", "B", "C", "D"], ["A B C D"])
    assert kept == ["A", "B", "C"] and dropped == ["D"]
    # A common first word isn't the user naming the firm; a repeated name is kept once.
    texts = ["Compare us with Endava for Acme's software work"]
    kept, dropped = kept_rivals(["Software Mind", "Endava", "endava"], texts)
    assert kept == ["Endava"] and dropped == ["Software Mind"]


# --- the main agent's competitor_analyst tool ---


def main_deps(seconds_left: float = 200.0) -> MainDeps:
    async def emit(kind: str, data: dict[str, Any]) -> None:
        return None

    deps = MainDeps(emit=emit, deadline=time.monotonic() + seconds_left, search=make_search())
    deps.competitor_analyst = fake_analyst  # type: ignore[assignment]
    return deps


calls: list[list[str]] = []


async def fake_analyst(ctx: MainDeps, rivals: list[str], *, call_id: str) -> HandoffResult:
    calls.append(rivals)
    ctx.battlecard = {"win_points": [{"id": "W1", "text": "Smart Pods add a team."}]}
    return HandoffResult(status="done", summary="Compared SSI with Endava.")


def responses(
    *parts_list: list[ToolCallPart], seen: list[AgentInfo] | None = None
) -> FunctionModel:
    queue = [ModelResponse(parts=parts) for parts in parts_list]
    queue.append(ModelResponse(parts=[TextPart("Done.")]))
    returned: list[str] = []

    def respond(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        if seen is not None:
            seen.append(info)
        last = messages[-1]
        if isinstance(last, ModelRequest):
            returned.extend(str(p.content) for p in last.parts if isinstance(p, ToolReturnPart))
        return queue.pop(0)

    model = FunctionModel(respond)
    model.returned = returned  # type: ignore[attr-defined]
    return model


@pytest.mark.anyio
async def test_the_tool_waits_for_the_brief_can_run_again_and_lists_win_points() -> None:
    calls.clear()
    brief: dict[str, Any] = {
        "company": "Example Co",
        "website": None,
        "about": [],
        "signals": [],
        "fit": {"explanation": "x", "based_on": [], "verdict": "possible", "ssi_services": []},
        "angle": "",
        "gaps": [],
    }
    model = responses(
        [ToolCallPart(BRIEF_TOOL, {"brief": brief}), ToolCallPart(ANALYST_TOOL, {})],  # refused
        [ToolCallPart(ANALYST_TOOL, {"rivals": ["Endava"]})],
        [ToolCallPart(ANALYST_TOOL, {})],  # a second call this run runs again (owner's call)
    )
    await build_main_agent(model).run("Who competes with Endava for Example Co?", deps=main_deps())
    returned: list[str] = model.returned  # type: ignore[attr-defined]
    assert calls == [["Endava"], []]
    assert any("Not handed off" in text for text in returned)
    assert any("win points: W1 Smart Pods add a team." in text for text in returned)


@pytest.mark.anyio
async def test_the_analyst_and_emailer_refuse_each_other_in_one_response() -> None:
    calls.clear()
    deps = main_deps()

    async def fake_emailer(ctx: MainDeps, job: Any, *, call_id: str) -> HandoffResult:
        raise AssertionError("the emailer must wait for the battlecard")

    deps.emailer = fake_emailer  # type: ignore[assignment]
    deps.brief = {"company": "Example Co"}
    model = responses(
        [ToolCallPart(ANALYST_TOOL, {}), ToolCallPart(EMAILER_TOOL, {"to_email": "a@b.example"})]
    )
    await build_main_agent(model).run("hi", deps=deps)
    returned: list[str] = model.returned  # type: ignore[attr-defined]
    # Run together, the email couldn't use the win points: both wait, neither runs.
    assert calls == []
    assert any("wait for competitor_analyst" in text for text in returned)
    assert any("call competitor_analyst on its own" in text for text in returned)


@pytest.mark.anyio
@pytest.mark.parametrize(("seconds_left", "offered"), [(200.0, True), (80.0, False)])
async def test_the_analyst_is_withdrawn_below_90_seconds(
    seconds_left: float, offered: bool
) -> None:
    seen: list[AgentInfo] = []
    await build_main_agent(responses(seen=seen)).run("hi", deps=main_deps(seconds_left))
    names = [tool.name for tool in seen[0].function_tools]
    assert (ANALYST_TOOL in names) is offered
    assert "plan_update" in names  # the other tools stay until 60 s


@pytest.mark.anyio
async def test_the_analyst_is_not_offered_without_web_search() -> None:
    seen: list[AgentInfo] = []
    deps = main_deps()
    deps.search = None
    await build_main_agent(responses(seen=seen)).run("hi", deps=deps)
    assert ANALYST_TOOL not in [tool.name for tool in seen[0].function_tools]


# --- reliability checks (M4-T9) ---


@pytest.mark.anyio
async def test_the_daily_search_cap_reached_mid_analysis_keeps_what_was_found() -> None:
    fake = FakeTavily(found(LISTICLE))

    async def today() -> int:  # the day's searches so far: the cap is hit after the first
        return len(fake.requests)

    ctx = Ctx(search=make_search(fake, per_day=1, today=today))
    model = script(search("retail software firms"), search("more firms"), battlecard(ENDAVA))
    outcome = await CompetitorAnalyst(model, searches_per_run=4)(ctx, [], call_id="h1")
    assert len(fake.requests) == 1  # the second search was refused without calling Tavily
    assert outcome.status == "done"  # the battlecard rests on the first search's results
    assert [c["name"] for c in ctx.of("competitors")[0]["competitors"]] == ["Endava"]


@pytest.mark.anyio
async def test_a_search_outage_in_the_analyst_ends_the_run_with_a_reply() -> None:
    # The real analyst, inside a main-agent run, with Tavily refusing the key.
    seen: list[AgentInfo] = []
    deps = main_deps()
    deps.search = make_search(FakeTavily(httpx2.Response(401)))
    deps.competitor_analyst = CompetitorAnalyst(script(search("retail software firms")))
    deps.brief = dict(BRIEF)
    model = responses([ToolCallPart(ANALYST_TOOL, {})], seen=seen)
    await build_main_agent(model).run("Who competes with us for Gymshark?", deps=deps)
    returned: list[str] = model.returned  # type: ignore[attr-defined]
    assert any("web search is unavailable" in text for text in returned)  # the handoff failed
    assert deps.search is None and deps.battlecard is None
    assert deps.brief == BRIEF  # the brief stays
    # The main agent's next request has no search to retry: it can only reply.
    assert "web_search" not in [tool.name for tool in seen[-1].function_tools]
