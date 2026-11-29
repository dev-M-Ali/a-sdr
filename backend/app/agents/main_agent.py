"""The main agent, A-SDR (contract: docs/agents/main-agent.md; plans: M1, M2).

One Pydantic AI agent. It researches, saves the prospect brief with a tool (`save_brief`, D-048)
and hands emails to the Emailer subagent (`emailer`, the handoff pattern); its output is always
a short text reply. Code enforces the limits (engineering.md, Caps): the request and token caps
are passed at run time (`USAGE_LIMITS`); this module withdraws the tools on the last allowed
request, near the deadline or after repeated tool failures, so the model writes its answer
instead of failing after spending; and it turns a `max_tokens` or refusal stop into a failure.
"""

import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Final, Literal

from pydantic import BaseModel
from pydantic_ai import Agent, RunContext
from pydantic_ai.messages import ModelResponse, ToolCallPart
from pydantic_ai.models import Model
from pydantic_ai.models.anthropic import AnthropicModelSettings
from pydantic_ai.tools import ToolDefinition
from pydantic_ai.usage import UsageLimits

from app.agents.brief import ProspectBrief
from app.agents.competitor_analyst import CompetitorAnalyst
from app.agents.emailer import Emailer, EmailJob
from app.agents.handoff import Handoffs, ModelStoppedError, StopGuard
from app.agents.lead_finder import LeadFinder
from app.checks.sources import check_brief
from app.tools.web_search import TOOL_NAME as SEARCH_TOOL
from app.tools.web_search import Emit, Source, WebSearch, offer_web_search, web_search

__all__ = ["BRIEF_TOOL", "USAGE_LIMITS", "MainDeps", "ModelStoppedError", "build_main_agent"]

_HERE = Path(__file__).resolve().parent
PROMPT: Final = (_HERE / "prompts" / "main_agent.md").read_text(encoding="utf-8")
SSI_PROFILE: Final = (_HERE / "ssi_profile.md").read_text(encoding="utf-8")
INSTRUCTIONS: Final = f"{PROMPT.strip()}\n\n<ssi_profile>\n{SSI_PROFILE.strip()}\n</ssi_profile>"

BRIEF_TOOL: Final = "save_brief"
EMAILER_TOOL: Final = "emailer"
LEAD_FINDER_TOOL: Final = "lead_finder"
ANALYST_TOOL: Final = "competitor_analyst"
REQUEST_LIMIT: Final = 12
USAGE_LIMITS: Final = UsageLimits(request_limit=REQUEST_LIMIT, total_tokens_limit=150_000)
MAX_TOKENS: Final = 12_000
WITHDRAW_TOOLS_BELOW_S: Final = 60.0
# The analyst is the longest subagent (up to 8 requests and 4 searches), so it goes first.
WITHDRAW_ANALYST_BELOW_S: Final = 90.0
MAX_CONSECUTIVE_TOOL_FAILURES: Final = 3
MAX_REQUEST_TIMEOUT_S: Final = 90.0
MAX_PLAN_STEPS: Final = 6
MAX_STEP_TITLE: Final = 80


@dataclass
class MainDeps:
    """Per-run state. `emit` publishes a public event (docs/agents/main-agent.md)."""

    emit: Emit
    deadline: float  # time.monotonic() value at which the run times out
    search: WebSearch | None = None  # None without a search key: the tool isn't offered
    emailer: Emailer | None = None  # None: the tool isn't offered
    competitor_analyst: CompetitorAnalyst | None = None  # None: the tool isn't offered
    lead_finder: LeadFinder | None = None  # None (no Hunter key): the tool isn't offered
    handoffs: Handoffs = field(default_factory=lambda: Handoffs(max_calls=6, max_gap_rounds=2))
    user_texts: list[str] = field(default_factory=list)  # this chat's user messages, oldest first
    brief: dict[str, Any] | None = None  # the chat's latest checked brief (this run's, once saved)
    brief_saved: bool = False
    battlecard: dict[str, Any] | None = None  # the chat's latest battlecard (this run's, saved)
    leads: list[dict[str, Any]] | None = None  # the chat's latest verified leads (this run's)
    lead_finder_called: bool = False
    sources: dict[str, Source] = field(default_factory=dict)
    plan: list[dict[str, str]] = field(default_factory=list)  # the last plan shown
    searches: int = 0
    analyst_searches: int = 0  # the Competitor Analyst's, across its calls in this run
    consecutive_tool_failures: int = 0

    def remaining(self) -> float:
        return self.deadline - time.monotonic()


@dataclass
class RunGuard(StopGuard):
    """Withdraws the tools when the model must answer now; fails bad stops (StopGuard)."""

    async def prepare_tools(
        self, ctx: RunContext[Any], tool_defs: list[ToolDefinition]
    ) -> list[ToolDefinition]:
        deps: MainDeps = ctx.deps
        if (
            ctx.usage.requests >= REQUEST_LIMIT - 1
            or deps.remaining() < WITHDRAW_TOOLS_BELOW_S
            or deps.consecutive_tool_failures >= MAX_CONSECUTIVE_TOOL_FAILURES
        ):
            return []
        if deps.remaining() < WITHDRAW_ANALYST_BELOW_S:
            return [tool for tool in tool_defs if tool.name != ANALYST_TOOL]
        return tool_defs


def _model_settings(ctx: RunContext[MainDeps]) -> AnthropicModelSettings:
    # A request's timeout, with 15 s to spare before the run's deadline (engineering.md, Caps).
    # On a streamed request it bounds each read, not the whole call: the run's own timeout
    # (`asyncio.timeout` in the run engine) is the hard bound.
    request_timeout = max(10.0, min(MAX_REQUEST_TIMEOUT_S, ctx.deps.remaining() - 15.0))
    return AnthropicModelSettings(
        max_tokens=MAX_TOKENS,
        anthropic_effort="medium",
        anthropic_cache_instructions=True,
        anthropic_cache_tool_definitions=True,
        request_timeout=request_timeout,
    )


class PlanStep(BaseModel):
    title: str
    status: Literal["pending", "doing", "done"]


async def plan_update(ctx: RunContext[MainDeps], steps: list[PlanStep]) -> str:
    """Show or revise your plan, which the user watches while you work.

    Call it first for a research request, in the same response as your first searches, and
    again alongside later tool calls as steps finish. Send the whole list each time.

    Args:
        steps: 3 to 5 short steps, in order, each pending, doing or done.
    """
    shown = [
        {"title": step.title.strip()[:MAX_STEP_TITLE], "status": step.status}
        for step in steps[:MAX_PLAN_STEPS]
        if step.title.strip()
    ]
    ctx.deps.plan = shown
    await ctx.deps.emit("plan", {"steps": shown})
    return "Plan shown to the user."


def _sibling(ctx: RunContext[MainDeps], tool_name: str) -> bool:
    """Whether the response that made this call also called `tool_name` (parallel calls)."""
    last = ctx.messages[-1] if ctx.messages else None
    return isinstance(last, ModelResponse) and any(
        isinstance(part, ToolCallPart) and part.tool_name == tool_name for part in last.parts
    )


async def save_brief(ctx: RunContext[MainDeps], brief: ProspectBrief) -> str:
    """Save the prospect brief once your research is done; the user sees it as a report card.

    Call it on its own, after your searches have returned, never in the same response as a
    search. Code checks every quote against its search result and removes any it can't find,
    then tells you how many facts passed. One brief per run.

    Args:
        brief: The prospect brief.
    """
    deps = ctx.deps
    if deps.brief_saved:
        return "A brief is already saved in this run. Don't save another; carry on."
    if _sibling(ctx, SEARCH_TOOL):
        return (
            "Not saved: call save_brief on its own, after your searches have returned, so "
            "every fact can be checked against its result."
        )
    checked, check = check_brief(brief, deps.sources)
    await deps.emit("brief", {"brief": checked, "check": check})
    deps.brief, deps.brief_saved = checked, True
    deps.leads = None  # leads found for an earlier brief are not this one's
    note = (
        f"Brief saved and shown to the user: {check['verified']} of {check['total']} facts "
        "verified."
    )
    if check["removed"]:
        note += f" {len(check['removed'])} removed because their quote wasn't found."
    return note


async def emailer(
    ctx: RunContext[MainDeps],
    lead_id: str | None = None,
    to_email: str | None = None,
    to_name: str | None = None,
    lead_with: list[str] | None = None,
) -> str:
    """Hand the cold email to the Emailer, who writes it from this chat's latest brief.

    Give either lead_id (a lead the Lead Finder verified in this chat) or to_email (an address
    the user gave in this chat), not both. Call it after save_brief has returned (or when the
    chat already has a brief), and after lead_finder has returned when you use a lead. Code
    checks the draft and sends it to the app's Sandbox mail; it never reaches a real inbox.
    The user sees the email, so don't repeat it. If the result says something is missing, ask
    the user for it or fix it, then call again.

    Args:
        lead_id: The lead's id from lead_finder's result, such as L1.
        to_email: The recipient's address exactly as the user wrote it.
        to_name: The recipient's name, only if the user wrote it (not needed with lead_id).
        lead_with: The brief's fact or signal ids (F1, G2...) the email should open with,
            plus a battlecard win point's id (W1...) to lead with SSI's edge.
    """
    deps = ctx.deps
    if deps.emailer is None:  # not offered then, so only a stray call gets here
        return "The Emailer isn't available right now. Tell the user."
    # Parallel tool calls: the Emailer would read the chat's older brief, maybe on another
    # company, while this run's research or save_brief is still in flight.
    if (
        _sibling(ctx, BRIEF_TOOL)
        or _sibling(ctx, SEARCH_TOOL)
        or (deps.searches and not deps.brief_saved)
    ):
        return (
            "Not handed off: save this run's brief with save_brief first, on its own, then call "
            "emailer so the email is written from it."
        )
    if _sibling(ctx, LEAD_FINDER_TOOL):
        return (
            "Not handed off: wait for lead_finder's result, then call emailer with the lead's id."
        )
    if _sibling(ctx, ANALYST_TOOL):
        return (
            "Not handed off: wait for competitor_analyst's result, then call emailer, with a "
            "win point's id in lead_with if one fits."
        )
    job = EmailJob(to_email=to_email, to_name=to_name, lead_with=lead_with or [], lead_id=lead_id)
    result = await deps.emailer(deps, job, call_id=ctx.tool_call_id or EMAILER_TOOL)
    return result.for_model()


async def lead_finder(ctx: RunContext[MainDeps]) -> str:
    """Hand the contact search to the Lead Finder, who finds a decision-maker at the brief's
    company and checks them on the web.

    Use it when the user wants outreach but gave no recipient's address. Call it on its own,
    after save_brief has returned (or when the chat already has a brief). Code takes the
    company and website from the brief and only searches when the brief rates SSI's fit strong
    or possible. The user sees the leads card, so don't repeat it. On success, call emailer
    with the lead's id (L1). If the result says something is missing, tell the user.
    """
    deps = ctx.deps
    if deps.lead_finder is None:  # not offered then, so only a stray call gets here
        return "The Lead Finder isn't available right now. Ask the user for an address."
    if deps.lead_finder_called:
        found = ", ".join(f"{lead['name']} ({lead['id']})" for lead in deps.leads or [])
        return f"Already done in this run. Leads: {found or 'none verified'}."
    if (
        _sibling(ctx, BRIEF_TOOL)
        or _sibling(ctx, SEARCH_TOOL)
        or _sibling(ctx, EMAILER_TOOL)
        or _sibling(ctx, ANALYST_TOOL)
        or (deps.searches and not deps.brief_saved)
    ):
        return (
            "Not handed off: save this run's brief with save_brief first, on its own, then call "
            "lead_finder on its own."
        )
    deps.lead_finder_called = True
    result = await deps.lead_finder(deps, call_id=ctx.tool_call_id or LEAD_FINDER_TOOL)
    return result.for_model()


async def offer_lead_finder(
    ctx: RunContext[MainDeps], tool_def: ToolDefinition
) -> ToolDefinition | None:
    return tool_def if ctx.deps.lead_finder is not None else None


async def competitor_analyst(ctx: RunContext[MainDeps], rivals: list[str] | None = None) -> str:
    """Hand the battlecard to the Competitor Analyst: up to 3 firms likely to compete with SSI
    for this prospect's work, checked facts on each, and win points from SSI's profile.

    Use it when the user asks about competitors, positioning or how SSI wins. Call it on its
    own, after save_brief has returned (or when the chat already has a brief). The user sees the
    battlecard, so don't repeat it. Its result lists the win points: to email afterwards, put
    the best fitting one's id (W1...) in emailer's lead_with with the brief's facts.

    Args:
        rivals: Rival firms the user named, exactly as the user wrote them; leave empty to let
            the analyst find them.
    """
    deps = ctx.deps
    if deps.competitor_analyst is None:  # not offered then, so only a stray call gets here
        return "The Competitor Analyst isn't available right now. Tell the user."
    if (
        _sibling(ctx, BRIEF_TOOL)
        or _sibling(ctx, SEARCH_TOOL)
        or _sibling(ctx, EMAILER_TOOL)
        or _sibling(ctx, LEAD_FINDER_TOOL)
        or (deps.searches and not deps.brief_saved)
    ):
        return (
            "Not handed off: save this run's brief with save_brief first, on its own, then call "
            "competitor_analyst on its own."
        )
    result = await deps.competitor_analyst(
        deps, rivals or [], call_id=ctx.tool_call_id or ANALYST_TOOL
    )
    note = _win_points_note(deps.battlecard) if result.status == "done" else ""
    return result.for_model() + note


def _win_points_note(battlecard: dict[str, Any] | None) -> str:
    points = (battlecard or {}).get("win_points") or []
    if not points:
        return ""
    return "\nwin points: " + "; ".join(f"{w['id']} {w['text']}" for w in points)


async def offer_competitor_analyst(
    ctx: RunContext[MainDeps], tool_def: ToolDefinition
) -> ToolDefinition | None:
    deps = ctx.deps
    return tool_def if deps.competitor_analyst is not None and deps.search is not None else None


async def offer_emailer(
    ctx: RunContext[MainDeps], tool_def: ToolDefinition
) -> ToolDefinition | None:
    return tool_def if ctx.deps.emailer is not None else None


def build_main_agent(model: Model) -> Agent[MainDeps, str]:
    agent: Agent[MainDeps, str] = Agent(
        model,
        name="main_agent",
        deps_type=MainDeps,
        output_type=str,
        instructions=INSTRUCTIONS,
        model_settings=_model_settings,
        capabilities=[RunGuard()],
    )
    agent.tool(plan_update)
    agent.tool(prepare=offer_web_search)(web_search)
    agent.tool(save_brief)
    agent.tool(prepare=offer_lead_finder)(lead_finder)
    agent.tool(prepare=offer_competitor_analyst)(competitor_analyst)
    agent.tool(prepare=offer_emailer)(emailer)

    @agent.instructions
    def search_note(ctx: RunContext[MainDeps]) -> str:
        if ctx.deps.search is not None:
            return ""
        return (
            "Web search is unavailable right now, so you can't research companies. If asked to "
            "research one, say so in one sentence and offer to answer questions about SSI's "
            "services instead. Don't write a brief from memory."
        )

    return agent
