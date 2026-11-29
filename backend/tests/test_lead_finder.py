"""The Lead Finder with a scripted model (FunctionModel), Hunter and Tavily stubbed: no spend."""

from dataclasses import dataclass, field
from typing import Any

import httpx2
import pytest
from pydantic_ai.messages import (
    ModelMessage,
    ModelRequest,
    ModelResponse,
    RetryPromptPart,
    ToolCallPart,
    ToolReturnPart,
)
from pydantic_ai.models.function import AgentInfo, FunctionModel

from app.agents.handoff import Handoffs
from app.agents.lead_finder import LeadFinder, find_domain
from app.tools.web_search import Source, WebSearch
from tests.fake_db import FakeDatabase
from tests.fake_hunter import FakeHunter, found, make_leads, person
from tests.fake_tavily import FakeTavily, make_search, result
from tests.fake_tavily import found as results

BRIEF: dict[str, Any] = {
    "company": "Formlabs",
    "website": "formlabs.com",
    "about": [],
    "signals": [],
    "fit": {"verdict": "possible", "ssi_services": ["Software development"]},
}
JANE_PAGE = result(
    1,
    url="https://news.example/formlabs-x1",
    content="At the launch, said Jane Doe, Chief Technology Officer at Formlabs, the X1 ships.",
)
SAM_PAGE = result(
    2,
    url="https://news.example/sam",
    content="Formlabs named Sam Lee its Chief Operating Officer in October.",
)


@dataclass
class Ctx:
    """The run state the Lead Finder reads (the main agent's MainDeps provides it)."""

    search: WebSearch | None
    brief: dict[str, Any] | None = field(default_factory=lambda: dict(BRIEF))
    user_texts: list[str] = field(default_factory=lambda: ["Research Formlabs and email them"])
    handoffs: Handoffs = field(default_factory=lambda: Handoffs(max_calls=6, max_gap_rounds=2))
    sources: dict[str, Source] = field(default_factory=dict)
    leads: list[dict[str, Any]] | None = None
    events: list[tuple[str, dict[str, Any]]] = field(default_factory=list)

    async def emit(self, kind: str, data: dict[str, Any]) -> dict[str, Any]:
        self.events.append((kind, data))
        return {"id": len(self.events), "type": kind, **data}

    def kinds(self) -> list[str]:
        return [kind for kind, _ in self.events]

    def of(self, kind: str) -> list[dict[str, Any]]:
        return [data for k, data in self.events if k == kind]

    @property
    def latest_user_text(self) -> str:
        return self.user_texts[-1] if self.user_texts else ""


def script(*steps: tuple[str, dict[str, Any]], retries: list[str] | None = None) -> FunctionModel:
    """Each step is one model response: a tool call by name with its arguments."""
    queue = list(steps)

    def respond(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        last = messages[-1]
        if retries is not None and isinstance(last, ModelRequest):
            # The output check's issues come back to the model with the output tool's result.
            retries.extend(
                str(p.content)
                for p in last.parts
                if isinstance(p, RetryPromptPart | ToolReturnPart)
                and "couldn't accept" in str(p.content)
            )
        tool, args = queue.pop(0)
        return ModelResponse(parts=[ToolCallPart(tool, args)])

    return FunctionModel(respond)


LOOKUP: tuple[str, dict[str, Any]] = ("leads_lookup", {})


def search(query: str) -> tuple[str, dict[str, Any]]:
    return ("search_web", {"query": query})


def verified(candidate: str, source: str, quote: str) -> tuple[str, dict[str, Any]]:
    contact = {"candidate_id": candidate, "evidence": {"source_id": source, "quote": quote}}
    return ("return_verified", {"contacts": [contact]})


NONE = ("none_verified", {"gaps": ["not confirmed on the web"]})
JANE_QUOTE = "said Jane Doe, Chief Technology Officer at Formlabs"


@pytest.mark.anyio
async def test_a_confirmed_candidate_is_saved_as_a_leads_event() -> None:
    db = FakeDatabase()
    ctx = Ctx(search=make_search(FakeTavily(results(JANE_PAGE))))
    model = script(LOOKUP, search("Jane Doe Formlabs CTO"), verified("C1", "S1", JANE_QUOTE))
    outcome = await LeadFinder(model, make_leads(db))(ctx, call_id="h1")

    assert outcome.status == "done" and "Jane Doe" in outcome.summary
    assert ctx.kinds() == [
        "handoff_started",
        "tool_started",
        "tool_finished",
        "tool_started",
        "tool_finished",
        "leads",
        "handoff_finished",
    ]
    # Its tool events are tagged with its name; the handoff events aren't tool events.
    assert all(data["agent"] == "lead_finder" for data in ctx.of("tool_started"))
    assert ctx.of("tool_started")[0]["tool"] == "lead_lookup"
    leads = ctx.of("leads")[0]
    assert leads["company"] == "Formlabs" and leads["domain"] == "formlabs.com"
    assert leads["check"] == {"candidates": 1, "verified": 1}
    contact = leads["contacts"][0]
    assert contact["id"] == "L1" and contact["name"] == "Jane Doe"
    assert contact["position"] == "Chief Technology Officer"
    assert contact["email"] == "jane.doe@formlabs.com"  # stored true, masked on the way out
    assert contact["source"]["url"] == "https://news.example/formlabs-x1"
    assert ctx.leads == leads["contacts"]
    assert outcome.ref == ctx.events.index(("leads", leads)) + 1


@pytest.mark.anyio
async def test_the_true_address_is_stored_for_masking_on_the_way_out() -> None:
    ctx = Ctx(search=make_search(FakeTavily(results(JANE_PAGE))))
    model = script(LOOKUP, search("Jane Doe Formlabs"), verified("C1", "S1", JANE_QUOTE))
    await LeadFinder(model, make_leads(FakeDatabase()))(ctx, call_id="h1")
    assert ctx.of("leads")[0]["contacts"][0]["email"] == "jane.doe@formlabs.com"


@pytest.mark.anyio
async def test_the_model_never_sees_an_address() -> None:
    seen: list[str] = []

    def respond(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        seen.append(str(messages))
        return ModelResponse(parts=[ToolCallPart(*(LOOKUP if len(seen) == 1 else NONE))])

    ctx = Ctx(search=make_search())
    await LeadFinder(FunctionModel(respond), make_leads(FakeDatabase()))(ctx, call_id="h1")
    assert "Jane" in seen[-1] and "@formlabs.com" not in seen[-1]


@pytest.mark.anyio
async def test_an_unconfirmed_candidate_is_replaced_by_the_next() -> None:
    fake = FakeHunter(found(person(), person("Sam", "Lee", "Chief Operating Officer")))
    tavily = FakeTavily(
        results(result(1, content="Formlabs makes 3D printers.")), results(SAM_PAGE)
    )
    ctx = Ctx(search=make_search(tavily))
    model = script(
        LOOKUP,
        search("Jane Doe Formlabs"),
        LOOKUP,
        search("Sam Lee Formlabs"),
        verified("C2", "S2", "Formlabs named Sam Lee its Chief Operating Officer"),
    )
    outcome = await LeadFinder(model, make_leads(FakeDatabase(), fake))(ctx, call_id="h1")
    assert outcome.status == "done"
    leads = ctx.of("leads")[0]
    assert [c["name"] for c in leads["contacts"]] == ["Sam Lee"]
    assert leads["check"] == {"candidates": 2, "verified": 1}
    assert len(fake.requests) == 1  # both candidates came in one call (one credit)


@pytest.mark.anyio
async def test_lookups_stop_at_the_retry_cap() -> None:
    fake = FakeHunter(found(person(), person("Sam", "Lee"), person("Ana", "Ruiz")))
    ctx = Ctx(search=make_search())
    model = script(LOOKUP, LOOKUP, LOOKUP, NONE)
    leads = make_leads(FakeDatabase(), fake, retries=1)
    outcome = await LeadFinder(model, leads)(ctx, call_id="h1")
    assert outcome.status == "needs_input"
    assert len(fake.requests) == 1
    summaries = [t["summary"] for t in ctx.of("tool_finished")]
    assert summaries == ["1 contact found", "1 contact found (cached)"]  # 1 + LEAD_RETRIES
    assert "leads" not in ctx.kinds()


@pytest.mark.anyio
async def test_a_real_quote_about_someone_else_is_rejected() -> None:
    retries: list[str] = []
    ctx = Ctx(search=make_search(FakeTavily(results(SAM_PAGE))))
    model = script(
        LOOKUP,
        search("Jane Doe Formlabs"),
        verified("C1", "S1", "Formlabs named Sam Lee its Chief Operating Officer"),
        NONE,
        retries=retries,
    )
    outcome = await LeadFinder(model, make_leads(FakeDatabase()))(ctx, call_id="h1")
    assert outcome.status == "needs_input" and "leads" not in ctx.kinds()
    assert any("doesn't name them" in text for text in retries)


@pytest.mark.anyio
async def test_a_quote_not_in_the_result_is_rejected() -> None:
    retries: list[str] = []
    ctx = Ctx(search=make_search(FakeTavily(results(JANE_PAGE))))
    model = script(
        LOOKUP,
        search("Jane Doe Formlabs"),
        verified("C1", "S1", "Jane Doe is the CEO of Formlabs"),
        NONE,
        retries=retries,
    )
    await LeadFinder(model, make_leads(FakeDatabase()))(ctx, call_id="h1")
    assert any("word for word" in text for text in retries)


@pytest.mark.anyio
async def test_a_source_that_does_not_name_the_company_is_rejected() -> None:
    retries: list[str] = []
    other = result(1, url="https://other.example/p", content="said Jane Doe, CTO at Acme Robotics")
    ctx = Ctx(search=make_search(FakeTavily(results(other))))
    model = script(
        LOOKUP,
        search("Jane Doe"),
        verified("C1", "S1", "said Jane Doe, CTO at Acme Robotics"),
        NONE,
        retries=retries,
    )
    await LeadFinder(model, make_leads(FakeDatabase()))(ctx, call_id="h1")
    assert any("doesn't mention Formlabs" in text for text in retries)


@pytest.mark.anyio
async def test_an_invented_candidate_id_is_rejected() -> None:
    retries: list[str] = []
    ctx = Ctx(search=make_search(FakeTavily(results(JANE_PAGE))))
    model = script(LOOKUP, search("Jane"), verified("C9", "S1", JANE_QUOTE), NONE, retries=retries)
    await LeadFinder(model, make_leads(FakeDatabase()))(ctx, call_id="h1")
    assert any("isn't a candidate" in text for text in retries)


@pytest.mark.anyio
@pytest.mark.parametrize("verdict", ["weak", "insufficient_evidence"])
async def test_a_weak_fit_spends_no_credit(verdict: str) -> None:
    fake = FakeHunter()
    ctx = Ctx(search=make_search())
    ctx.brief = {**BRIEF, "fit": {"verdict": verdict}}
    outcome = await LeadFinder(script(), make_leads(FakeDatabase(), fake))(ctx, call_id="h1")
    assert outcome.status == "needs_input" and "fit" in outcome.summary
    assert not fake.requests and ctx.handoffs.usage.requests == 0


@pytest.mark.anyio
async def test_no_brief_or_no_domain_asks_for_it() -> None:
    no_brief = Ctx(search=make_search(), brief=None)
    outcome = await LeadFinder(script(), make_leads(FakeDatabase()))(no_brief, call_id="h1")
    assert outcome.status == "needs_input" and "brief" in outcome.summary

    no_site = Ctx(search=make_search())
    no_site.brief = {**BRIEF, "website": None}
    outcome = await LeadFinder(script(), make_leads(FakeDatabase()))(no_site, call_id="h1")
    assert outcome.status == "needs_input" and "website" in outcome.summary


def test_domain_comes_from_the_brief_else_the_users_messages() -> None:
    assert find_domain(BRIEF, []) == "formlabs.com"
    no_site = {**BRIEF, "website": None}
    assert find_domain(no_site, ["Research Formlabs (formlabs.com) and email them"]) == (
        "formlabs.com"
    )
    assert find_domain(no_site, ["write to jane@formlabs.com"]) is None  # not an address
    assert find_domain(no_site, ["Research Formlabs"]) is None
    # Only the latest message, and only a domain that goes with the company.
    assert find_domain(no_site, ["Research Formlabs (formlabs.com)", "Email them"]) is None
    assert find_domain(no_site, ["Research Formlabs, a Node.js shop"]) is None
    assert find_domain(no_site, ["Research Formlabs and gymshark.com"]) is None
    zipline = {**BRIEF, "company": "Zipline", "website": None}
    assert find_domain(zipline, ["Research Zipline (flyzipline.com)"]) == "flyzipline.com"


@pytest.mark.anyio
async def test_hunter_unavailable_asks_for_an_address() -> None:
    fake = FakeHunter(httpx2.Response(429))
    ctx = Ctx(search=make_search())
    model = script(LOOKUP, NONE)
    outcome = await LeadFinder(model, make_leads(FakeDatabase(), fake))(ctx, call_id="h1")
    assert outcome.status == "needs_input" and "unavailable" in outcome.summary
    assert outcome.gaps and "address" in outcome.gaps[0]
    assert ctx.of("tool_finished")[0]["status"] == "failed"


@pytest.mark.anyio
async def test_the_daily_cap_asks_for_an_address() -> None:
    ctx = Ctx(search=make_search())
    model = script(LOOKUP, NONE)
    leads = make_leads(FakeDatabase(), per_day=0)
    outcome = await LeadFinder(model, leads)(ctx, call_id="h1")
    assert outcome.status == "needs_input" and "used up" in outcome.summary


@pytest.mark.anyio
async def test_web_search_unavailable_asks_for_an_address() -> None:
    ctx = Ctx(search=make_search(FakeTavily(httpx2.Response(401))))
    model = script(LOOKUP, search("Jane Doe Formlabs"))
    outcome = await LeadFinder(model, make_leads(FakeDatabase()))(ctx, call_id="h1")
    assert outcome.status == "needs_input" and outcome.gaps


@pytest.mark.anyio
async def test_its_searches_have_their_own_cap_and_continue_the_runs_source_ids() -> None:
    tavily = FakeTavily(results(JANE_PAGE))
    ctx = Ctx(search=make_search(tavily, per_run=4))
    ctx.sources["S1"] = Source("S1", "Main agent's", "https://a.example", "a.example", None, "x")
    model = script(
        LOOKUP,
        search("one"),
        search("two"),
        verified("C1", "S2", JANE_QUOTE),
    )
    leads = make_leads(FakeDatabase(), retries=0)  # 1 lookup → 1 search allowed
    outcome = await LeadFinder(model, leads)(ctx, call_id="h1")
    assert len(tavily.requests) == 1  # the second search was refused by its own cap
    assert outcome.status == "done" and "S2" in ctx.sources


@pytest.mark.anyio
async def test_a_quote_saying_they_left_is_rejected() -> None:
    retries: list[str] = []
    left = result(1, url="https://news.example/l", content="Jane Doe left Formlabs in 2023.")
    ctx = Ctx(search=make_search(FakeTavily(results(left))))
    model = script(
        LOOKUP,
        search("Jane Doe Formlabs"),
        verified("C1", "S1", "Jane Doe left Formlabs in 2023"),
        NONE,
        retries=retries,
    )
    await LeadFinder(model, make_leads(FakeDatabase()))(ctx, call_id="h1")
    assert any("no longer hold" in text for text in retries)


@pytest.mark.anyio
async def test_a_repeated_candidate_is_saved_once() -> None:
    ctx = Ctx(search=make_search(FakeTavily(results(JANE_PAGE))))
    twice = {"candidate_id": "C1", "evidence": {"source_id": "S1", "quote": JANE_QUOTE}}
    model = script(
        LOOKUP,
        search("Jane Doe Formlabs"),
        ("return_verified", {"contacts": [twice, twice]}),
    )
    leads = make_leads(FakeDatabase(), per_company=2)
    await LeadFinder(model, leads)(ctx, call_id="h1")
    assert [c["name"] for c in ctx.of("leads")[0]["contacts"]] == ["Jane Doe"]


@pytest.mark.anyio
async def test_a_verified_contact_survives_a_later_failed_lookup() -> None:
    fake = FakeHunter(found(person()), httpx2.Response(429))
    ctx = Ctx(search=make_search(FakeTavily(results(JANE_PAGE))))
    model = script(LOOKUP, search("Jane Doe Formlabs"), LOOKUP, verified("C1", "S1", JANE_QUOTE))
    leads = make_leads(FakeDatabase(), fake, retries=1)
    outcome = await LeadFinder(model, leads)(ctx, call_id="h1")
    assert outcome.status == "done"


@pytest.mark.anyio
async def test_each_saved_lead_names_its_company_and_old_leads_are_cleared() -> None:
    ctx = Ctx(search=make_search(FakeTavily(results(JANE_PAGE))))
    ctx.leads = [{"id": "L1", "name": "Old Lead", "company": "Elsewhere"}]
    model = script(LOOKUP, search("Jane Doe Formlabs"), verified("C1", "S1", JANE_QUOTE))
    await LeadFinder(model, make_leads(FakeDatabase()))(ctx, call_id="h1")
    assert ctx.leads is not None and [c["company"] for c in ctx.leads] == ["Formlabs"]
