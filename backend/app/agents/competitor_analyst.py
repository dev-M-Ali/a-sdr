"""The Competitor Analyst subagent (contract: docs/agents/competitor-analyst.md; plan: M4;
D-053, D-049).

Writes a battlecard for the chat's prospect: up to 3 firms likely to compete with SSI for the
work, checked facts on each, and win points from SSI's profile. Its one tool is the shared web
search; code checks every fact and win point (`checks/competitors.py`) before it is shown or can
reach an email.
"""

import dataclasses
import json
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Final, Protocol

from pydantic_ai import Agent, ModelRetry, RunContext
from pydantic_ai.exceptions import UnexpectedModelBehavior, UsageLimitExceeded
from pydantic_ai.models import Model
from pydantic_ai.models.anthropic import AnthropicModelSettings
from pydantic_ai.output import ToolOutput
from pydantic_ai.usage import RunUsage, UsageLimits

from app.agents.battlecard import CompetitorAnalysis, NeedsInput
from app.agents.handoff import Emit, HandoffResult, Handoffs, StopGuard, hand_off
from app.agents.profile import numbered_profile
from app.checks.competitors import MAX_RIVALS, check_battlecard, name_words
from app.tools.web_search import (
    SearchUnavailableError,
    Source,
    WebSearch,
    offer_web_search,
    web_search,
)

_HERE = Path(__file__).resolve().parent
PROMPT: Final = (_HERE / "prompts" / "competitor_analyst.md").read_text(encoding="utf-8").strip()

AGENT: Final = "competitor_analyst"
# The shared web_search, under another name: the gateway drops a tool named exactly
# "web_search" for Haiku (M3, checked live 2026-11-29). Its public events keep the name
# web_search, so the daily search count still covers them.
SEARCH_TOOL: Final = "search_web"
USAGE_LIMITS: Final = UsageLimits(request_limit=8, total_tokens_limit=120_000)
MAX_TOKENS: Final = 6_000
MAX_REQUEST_TIMEOUT_S: Final = 60.0
CHECK_RETRIES: Final = 2
ALL_SERVICES: Final = (
    "AI services",
    "Data and analytics",
    "Cloud services",
    "Digital consulting",
    "Software development",
    "Industry 4.0",
)
_WORD = re.compile(r"[^\W_]+")


class AnalystContext(Protocol):
    """The run state the Competitor Analyst uses. The main agent's `MainDeps` provides it."""

    @property
    def emit(self) -> Emit: ...
    @property
    def handoffs(self) -> Handoffs: ...
    @property
    def brief(self) -> dict[str, Any] | None: ...
    @property
    def user_texts(self) -> list[str]: ...
    @property
    def latest_user_text(self) -> str: ...  # the message that started this run ("" if scheduled)
    @property
    def sources(self) -> dict[str, Source]: ...

    search: WebSearch | None  # set to None after an outage, so the main agent stops searching
    battlecard: dict[str, Any] | None  # set once this run's battlecard is saved
    analyst_searches: int  # this run's searches by the analyst, across its calls

    def remaining(self) -> float: ...


@dataclass
class AnalystDeps:
    """One call's state. It provides `SearchDeps`, so the shared `web_search` runs here with its
    own per-call cap and the run's source registry (ids continue S7…)."""

    run_emit: Emit
    search: WebSearch | None
    sources: dict[str, Source]
    prospect: str
    named: list[str]
    remaining: Callable[[], float]  # the run's seconds left, for request timeouts
    searches: int = 0
    consecutive_tool_failures: int = 0
    shown: dict[str, Any] | None = field(default=None)  # the checked battlecard, once it passes
    check: dict[str, Any] | None = field(default=None)

    async def emit(self, kind: str, data: dict[str, Any]) -> object:
        """The run's emit, with this agent's tool events tagged (`agent` on tool events)."""
        if kind in ("tool_started", "tool_finished"):
            data = {**data, "agent": AGENT}
        return await self.run_emit(kind, data)


def _model_settings(ctx: RunContext[AnalystDeps]) -> AnthropicModelSettings:
    # Each request ends 15 s before the run's deadline, as the main agent's do.
    timeout = max(10.0, min(MAX_REQUEST_TIMEOUT_S, ctx.deps.remaining() - 15.0))
    return AnthropicModelSettings(
        max_tokens=MAX_TOKENS,
        anthropic_effort="low",
        anthropic_cache_instructions=True,
        request_timeout=timeout,
    )


def build_analyst_agent(model: Model) -> Agent[AnalystDeps, CompetitorAnalysis | NeedsInput]:
    agent: Agent[AnalystDeps, CompetitorAnalysis | NeedsInput] = Agent(
        model,
        name=AGENT,
        deps_type=AnalystDeps,
        output_type=[
            ToolOutput(
                CompetitorAnalysis, name="return_battlecard", description="Return the battlecard."
            ),
            ToolOutput(
                NeedsInput,
                name="needs_input",
                description="Only when the job gives you nothing to work with: say what's missing.",
            ),
        ],
        instructions=PROMPT,
        model_settings=_model_settings,
        retries=CHECK_RETRIES,
        capabilities=[StopGuard()],
    )
    agent.tool(prepare=offer_web_search, name=SEARCH_TOOL)(web_search)

    @agent.output_validator
    def check(
        ctx: RunContext[AnalystDeps], output: CompetitorAnalysis | NeedsInput
    ) -> CompetitorAnalysis | NeedsInput:
        if isinstance(output, CompetitorAnalysis):
            deps = ctx.deps
            shown, check, issues = check_battlecard(
                output, deps.sources, prospect=deps.prospect, named=deps.named
            )
            if issues:
                raise ModelRetry("Code couldn't accept this battlecard:\n- " + "\n- ".join(issues))
            deps.shown, deps.check = shown, check
        return output

    return agent


def kept_rivals(rivals: list[str], user_texts: list[str]) -> tuple[list[str], list[str]]:
    """Rival names the user wrote (the name, or its first identifying word, as a whole word in a
    user message), each once, at most 3; and the names dropped."""
    words = {w.lower() for text in user_texts for w in _WORD.findall(text)}
    kept: list[str] = []
    dropped: list[str] = []
    for raw in rivals:
        name = " ".join(raw.split())
        if not _WORD.search(name) or any(name.lower() == k.lower() for k in kept):
            continue
        written = name_words(name)[0] in words or any(
            re.search(rf"(?<![^\W_]){re.escape(name)}(?![^\W_])", text, re.IGNORECASE)
            for text in user_texts
        )
        (kept if written and len(kept) < MAX_RIVALS else dropped).append(name)
    return kept, dropped


def _job_message(brief: dict[str, Any], named: list[str], latest: str) -> str:
    """The analyst's input, built by code in a fixed order (no main-agent prose)."""
    services = (brief.get("fit") or {}).get("ssi_services") or list(ALL_SERVICES)
    job = {
        "prospect": brief.get("company", ""),
        "prospect_website": brief.get("website"),
        "about_the_prospect": [fact.get("text", "") for fact in brief.get("about", [])],
        "ssi_services_that_fit": services,
        "rivals_named_by_the_salesperson": named,
    }
    return (
        f"<job>\n{json.dumps(job, ensure_ascii=False, indent=1)}\n</job>\n\n"
        f"<ssi_profile>\n{numbered_profile()}\n</ssi_profile>\n\n"
        f"<salesperson_message>\n{latest}\n</salesperson_message>"
    )


class CompetitorAnalyst:
    """The main agent's `competitor_analyst` tool runs this through the handoff helper."""

    def __init__(self, model: Model, searches_per_run: int = 4) -> None:
        self.agent = build_analyst_agent(model)
        self.searches_per_run = searches_per_run

    async def __call__(
        self, ctx: AnalystContext, rivals: list[str], *, call_id: str
    ) -> HandoffResult:
        brief = ctx.brief
        prospect = (brief or {}).get("company") or "the prospect"
        named, dropped = kept_rivals(rivals, ctx.user_texts)
        missing: HandoffResult | None = None
        if brief is None:
            missing = HandoffResult(
                status="needs_input",
                summary="No battlecard: this chat has no prospect brief yet.",
                gaps=["a prospect brief: research the company first"],
            )
        elif (brief.get("fit") or {}).get("verdict") == "insufficient_evidence":
            missing = HandoffResult(
                status="needs_input",
                summary=f"No battlecard: the brief on {prospect} has too little to go on.",
                gaps=[f"more public information on what {prospect} does"],
            )
        search = ctx.search
        if search is not None:  # its own cap per run, shared by its calls; the daily cap is shared
            allowance = max(0, self.searches_per_run - ctx.analyst_searches)
            search = dataclasses.replace(search, max_per_run=allowance)
        latest = ctx.latest_user_text

        async def work(usage: RunUsage) -> HandoffResult:
            if missing is not None or brief is None:
                return missing or HandoffResult(status="failed", summary="No brief.")
            deps = AnalystDeps(
                run_emit=ctx.emit,
                search=search,
                sources=ctx.sources,
                prospect=prospect,
                named=named,
                remaining=ctx.remaining,
            )
            not_verified = HandoffResult(
                status="needs_input",
                summary=f"Couldn't verify any competitor for {prospect} this time.",
                gaps=["rival firms to compare, named by the user"],
            )
            try:
                result = await self.agent.run(
                    _job_message(brief, named, latest),
                    deps=deps,
                    usage=usage,
                    usage_limits=USAGE_LIMITS,
                )
            except SearchUnavailableError:
                ctx.search = None  # the main agent's searches would fail too: end with a reply
                return HandoffResult(
                    status="failed", summary="No battlecard: web search is unavailable right now."
                )
            except UnexpectedModelBehavior, UsageLimitExceeded:
                return not_verified  # the check failed too often, or the limits were hit
            finally:
                ctx.analyst_searches += deps.searches
            if isinstance(result.output, NeedsInput) or deps.shown is None:
                gaps = result.output.gaps if isinstance(result.output, NeedsInput) else []
                return not_verified.model_copy(
                    update={"gaps": [g.strip() for g in gaps if g.strip()][:4] or not_verified.gaps}
                )
            shown = {**deps.shown, "named": named}
            return await self._save(ctx, shown, deps.check or {}, dropped)

        who = f"{', '.join(named)} for {prospect}" if named else f"{prospect}'s likely competitors"
        return await hand_off(
            ctx.handoffs,
            ctx.emit,
            agent=AGENT,
            call_id=call_id,
            summary=f"Battlecard: {who}",
            work=work,
        )

    async def _save(
        self,
        ctx: AnalystContext,
        shown: dict[str, Any],
        check: dict[str, Any],
        dropped: list[str],
    ) -> HandoffResult:
        event = await ctx.emit("competitors", {**shown, "check": check})
        ctx.battlecard = shown
        rivals = [c["name"] for c in shown["competitors"]]
        names = ", ".join(rivals[:-1]) + (f" and {rivals[-1]}" if len(rivals) > 1 else rivals[0])
        points = len(shown["win_points"])
        summary = (
            f"Compared SSI with {names}: {check['verified']} of {check['total']} facts verified, "
            f"{points} win point{'s' if points != 1 else ''}."
        )
        gaps = (
            [f"rivals not used (not written by the user): {', '.join(dropped)}"] if dropped else []
        )
        return HandoffResult(
            status="done",
            ref=event.get("id") if isinstance(event, dict) else None,
            summary=summary,
            gaps=gaps,
        )
