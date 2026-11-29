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
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Final, Literal
from uuid import UUID
from zoneinfo import ZoneInfo

from pydantic import BaseModel
from pydantic_ai import Agent, RunContext
from pydantic_ai.messages import ModelResponse, ToolCallPart
from pydantic_ai.models import Model
from pydantic_ai.models.anthropic import AnthropicModelSettings
from pydantic_ai.tools import ToolDefinition
from pydantic_ai.usage import UsageLimits

from app.agents.brief import BriefUpdate, ProspectBrief
from app.agents.competitor_analyst import CompetitorAnalyst
from app.agents.emailer import Emailer, EmailJob
from app.agents.handoff import Handoffs, ModelStoppedError, StopGuard
from app.agents.lead_finder import QUALIFIED_FITS, LeadFinder, find_domain
from app.checks.sources import check_brief, merge_brief
from app.db import Database, DatabaseUnavailableError
from app.timers import (
    MAX_LABEL_CHARS,
    MAX_PROMPT_CHARS,
    TIMERS_PER_RUN,
    UNCAPPED_WITHIN,
    due_time,
    local_text,
)
from app.tools.web_search import TOOL_NAME as SEARCH_TOOL
from app.tools.web_search import Emit, Source, WebSearch, offer_web_search, web_search

__all__ = [
    "BRIEF_TOOL",
    "TIMER_TOOL",
    "UPDATE_TOOL",
    "USAGE_LIMITS",
    "MainDeps",
    "ModelStoppedError",
    "build_main_agent",
]

_HERE = Path(__file__).resolve().parent
PROMPT: Final = (_HERE / "prompts" / "main_agent.md").read_text(encoding="utf-8")
SSI_PROFILE: Final = (_HERE / "ssi_profile.md").read_text(encoding="utf-8")
INSTRUCTIONS: Final = f"{PROMPT.strip()}\n\n<ssi_profile>\n{SSI_PROFILE.strip()}\n</ssi_profile>"

BRIEF_TOOL: Final = "save_brief"
UPDATE_TOOL: Final = "update_brief"
UPDATES_PER_RUN: Final = 2
EMAILER_TOOL: Final = "emailer"
LEAD_FINDER_TOOL: Final = "lead_finder"
ANALYST_TOOL: Final = "competitor_analyst"
TIMER_TOOL: Final = "schedule_timer"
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
    # The message that started this run; empty in a scheduled run (its prompt is the agent's own
    # words, never user text: D-054).
    latest_user_text: str = ""
    brief: dict[str, Any] | None = None  # the chat's latest checked brief (this run's, once saved)
    brief_check: dict[str, Any] | None = None  # that brief's source check
    brief_saved: bool = False
    brief_updated: bool = False  # update_brief added to the chat's brief in this run
    updates: int = 0  # update_brief calls that ran (added something or not)
    website_asked: bool = False  # lead_finder asked for the website to be found first
    battlecard: dict[str, Any] | None = None  # the chat's latest battlecard (this run's, saved)
    leads: list[dict[str, Any]] | None = None  # the chat's latest verified leads (this run's)
    emails: list[dict[str, Any]] = field(default_factory=list)  # the chat's sent emails (M5)
    lead_finder_called: bool = False
    sources: dict[str, Source] = field(default_factory=dict)
    plan: list[dict[str, str]] = field(default_factory=list)  # the last plan shown
    searches: int = 0
    analyst_searches: int = 0  # the Competitor Analyst's, across its calls in this run
    consecutive_tool_failures: int = 0
    # Timers (M5, D-054): None without a database, so the tool isn't offered.
    db: Database | None = None
    chat_id: UUID | None = None
    run_id: UUID | None = None
    tz: ZoneInfo = field(default_factory=lambda: ZoneInfo("UTC"))
    max_pending_timers: int = 100
    timers_set: int = 0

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


NOT_SAVED: Final = (
    "Not handed off: add this run's findings to the brief first (update_brief for this chat's "
    "company, save_brief only to research a different company), on its own,"
)


def _unsaved_research(deps: MainDeps) -> bool:
    """This run searched, but hasn't saved a brief or tried to update the chat's brief. A tried
    update counts: its search may simply have found nothing to add."""
    return bool(deps.searches) and not (deps.brief_saved or deps.brief_updated or deps.updates)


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
    deps.brief, deps.brief_check, deps.brief_saved = checked, check, True
    deps.leads = None  # leads found for an earlier brief are not this one's
    note = (
        f"Brief saved and shown to the user: {check['verified']} of {check['total']} facts "
        "verified."
    )
    if check["removed"]:
        note += f" {len(check['removed'])} removed because their quote wasn't found."
    return note


async def update_brief(ctx: RunContext[MainDeps], update: BriefUpdate) -> str:
    """Add what this run's searches found to the chat's saved brief on the same company: its
    website, new facts or signals, and gaps found or still missing. The user sees the updated
    brief card.

    Use it when a follow-up needs something the brief lacks (its website before lead_finder, a
    figure the user asks about), instead of a new save_brief, which would replace the brief and
    the chat's leads. Call it once, on its own, after your searches have returned. Code checks
    every quote and the website against this run's results; fit and angle stay as researched.

    Args:
        update: What to add.
    """
    deps = ctx.deps
    if deps.brief is None:
        return "Not updated: this chat has no brief yet. Research the company and save_brief."
    if any(
        _sibling(ctx, tool)
        for tool in (SEARCH_TOOL, BRIEF_TOOL, EMAILER_TOOL, LEAD_FINDER_TOOL, ANALYST_TOOL)
    ):
        return (
            "Not updated: call update_brief on its own, after your searches have returned, "
            "so every item can be checked against its result."
        )
    last = ctx.messages[-1] if ctx.messages else None
    calls = (
        sum(isinstance(p, ToolCallPart) and p.tool_name == UPDATE_TOOL for p in last.parts)
        if isinstance(last, ModelResponse)
        else 0
    )
    if calls > 1:
        return "Not updated: put everything to add in one update_brief call."
    if deps.updates >= UPDATES_PER_RUN:
        return "Not updated: a run can update the brief at most twice. Carry on with what it has."
    deps.updates += 1  # reserved before any await: a response's tool calls run in parallel
    merged, check, added, notes = merge_brief(deps.brief, deps.brief_check, update, deps.sources)
    website_added = merged["website"] != deps.brief.get("website")
    if not added and not website_added:
        return "Nothing added, so the brief is unchanged: " + "; ".join(
            notes or ["the update had no facts, signals or website"]
        )
    deps.brief, deps.brief_check = merged, check
    await deps.emit("brief", {"brief": merged, "check": check, "updated": True})
    deps.brief_updated = True
    done = []
    if added:
        done.append("added " + ", ".join(added))
    if website_added:
        done.append(f"website {merged['website']}")
    note = f"Brief updated and shown to the user: {'; '.join(done)}."
    if merged["gaps"]:
        note += " Gaps now: " + "; ".join(merged["gaps"]) + "."
    if notes:
        note += " Notes: " + "; ".join(notes) + "."
    return note


async def emailer(
    ctx: RunContext[MainDeps],
    lead_id: str | None = None,
    to_email: str | None = None,
    to_name: str | None = None,
    lead_with: list[str] | None = None,
    instructions: str | None = None,
) -> str:
    """Hand an email to the Emailer, who writes it from this chat's latest brief and its
    earlier emails to the same recipient.

    Give either lead_id (a lead the Lead Finder verified in this chat) or to_email (an address
    the user gave in this chat), not both. When this run researches, call it after save_brief
    has returned, and after lead_finder has returned when you use a lead; an address the user
    gave needs no brief. Without instructions it writes a first-touch cold email. Code
    checks the draft and sends it to the app's Sandbox mail; it never reaches a real inbox.
    The user sees the email, so don't repeat it. If the result says something is missing, ask
    the user for it or fix it, then call again.

    Args:
        lead_id: The lead's id from lead_finder's result, such as L1.
        to_email: The recipient's address exactly as the user wrote it.
        to_name: The recipient's name, only if the user wrote it (not needed with lead_id).
        lead_with: The brief's fact or signal ids (F1, G2...) the email should open with,
            plus a battlecard win point's id (W1...) to lead with SSI's edge.
        instructions: For anything but a first-touch cold email (a follow-up, a meeting request,
            a reply): one or two plain sentences on the email's purpose and its ask, at most
            300 characters, with no facts, numbers, links or addresses.
    """
    deps = ctx.deps
    if deps.emailer is None:  # not offered then, so only a stray call gets here
        return "The Emailer isn't available right now. Tell the user."
    # Parallel tool calls: the Emailer would read the chat's older brief, maybe on another
    # company, while this run's research or save_brief is still in flight.
    if (
        _sibling(ctx, BRIEF_TOOL)
        or _sibling(ctx, UPDATE_TOOL)
        or _sibling(ctx, SEARCH_TOOL)
        or _unsaved_research(deps)
    ):
        return f"{NOT_SAVED} then call emailer so the email is written from it."
    if _sibling(ctx, LEAD_FINDER_TOOL):
        return (
            "Not handed off: wait for lead_finder's result, then call emailer with the lead's id."
        )
    if _sibling(ctx, ANALYST_TOOL):
        return (
            "Not handed off: wait for competitor_analyst's result, then call emailer, with a "
            "win point's id in lead_with if one fits."
        )
    job = EmailJob(
        to_email=to_email,
        to_name=to_name,
        lead_with=lead_with or [],
        lead_id=lead_id,
        instructions=instructions,
    )
    result = await deps.emailer(deps, job, call_id=ctx.tool_call_id or EMAILER_TOOL)
    return result.for_model()


async def lead_finder(ctx: RunContext[MainDeps]) -> str:
    """Hand the contact search to the Lead Finder, who finds a decision-maker at the brief's
    company and checks them on the web.

    Use it when the user wants outreach but gave no recipient's address. Call it on its own,
    after save_brief has returned (or when the chat already has a brief). Code takes the
    company and website from the brief and only searches when the brief rates SSI's fit strong
    or possible; when the brief has no website, find it and add it with update_brief first.
    The user sees the leads card, so don't repeat it. On success, call emailer with the lead's
    id (L1). If the result says something is missing, tell the user.
    """
    deps = ctx.deps
    if deps.lead_finder is None:  # not offered then, so only a stray call gets here
        return "The Lead Finder isn't available right now. Ask the user for an address."
    if deps.lead_finder_called:
        found = ", ".join(f"{lead['name']} ({lead['id']})" for lead in deps.leads or [])
        return f"Already done in this run. Leads: {found or 'none verified'}."
    if (
        _sibling(ctx, BRIEF_TOOL)
        or _sibling(ctx, UPDATE_TOOL)
        or _sibling(ctx, SEARCH_TOOL)
        or _sibling(ctx, EMAILER_TOOL)
        or _sibling(ctx, ANALYST_TOOL)
        or _unsaved_research(deps)
    ):
        return f"{NOT_SAVED} then call lead_finder on its own."
    if (
        not deps.website_asked
        and deps.brief is not None
        and (deps.brief.get("fit") or {}).get("verdict") in QUALIFIED_FITS
        and find_domain(deps.brief, [deps.latest_user_text]) is None
        and deps.search is not None
        and deps.searches < deps.search.max_per_run
        and deps.updates < UPDATES_PER_RUN
    ):
        # Without a website the Lead Finder can't look anyone up: keep its one call for later.
        # Asked once per run: if search doesn't find the site, the next call asks the user.
        deps.website_asked = True
        return (
            f"Not handed off: {deps.brief.get('company') or 'the company'}'s brief has no "
            "website. Search for its official site, add it with update_brief, then call "
            "lead_finder. If search can't find it, ask the user for it."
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
        or _sibling(ctx, UPDATE_TOOL)
        or _sibling(ctx, SEARCH_TOOL)
        or _sibling(ctx, EMAILER_TOOL)
        or _sibling(ctx, LEAD_FINDER_TOOL)
        or _unsaved_research(deps)
    ):
        return f"{NOT_SAVED} then call competitor_analyst on its own."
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


async def schedule_timer(
    ctx: RunContext[MainDeps],
    prompt: str,
    label: str,
    in_minutes: int | None = None,
    at_local: str | None = None,
    new_chat: bool = False,
) -> str:
    """Schedule a task for later: the user sees it under the bell and runs it when it is due
    (or earlier); nothing runs unattended.

    Use it when the user asks for something later or for a sequence over time (a follow-up
    email in three days, a re-check next week): do what is due now first, then call it once per
    later step, on its own, after the step it follows has returned. The prompt is a note to your
    future self that must stand on its own: name the company, the recipient (a lead id such as
    L1, or the address the user gave) and what to do. Give exactly one of in_minutes or at_local.

    Args:
        prompt: What to do when it runs, in at most 500 characters.
        label: A short title the user sees, such as "Follow-up email to Formlabs" (at most 60).
        in_minutes: Minutes from now (1 to 20160, which is 14 days).
        at_local: A local date and time in the user's time zone, as YYYY-MM-DDTHH:MM.
        new_chat: True only for work unrelated to this chat; by default it continues this chat,
            which holds the brief, leads and earlier emails.
    """
    deps = ctx.deps
    if deps.db is None or deps.chat_id is None:  # not offered then
        return "Timers aren't available right now. Tell the user."
    if any(_sibling(ctx, tool) for tool in (EMAILER_TOOL, LEAD_FINDER_TOOL, ANALYST_TOOL)):
        return (
            "Not scheduled: wait for that step's result, then call schedule_timer on its own, "
            "so a follow-up is only set once the step it follows has worked."
        )
    prompt, label = prompt.strip(), label.strip()
    if not prompt or not label:
        return "Not scheduled: give both a prompt and a label."
    if len(prompt) > MAX_PROMPT_CHARS:
        return f"Not scheduled: the prompt has {len(prompt)} characters; keep it to 500."
    if len(label) > MAX_LABEL_CHARS:
        return f"Not scheduled: the label has {len(label)} characters; keep it to 60."
    if deps.timers_set >= TIMERS_PER_RUN:
        return "Not scheduled: a run can set at most 3 timers. Tell the user what you set."
    due = due_time(in_minutes=in_minutes, at_local=at_local, tz=deps.tz)
    if isinstance(due, str):
        return f"Not scheduled: {due}"
    deps.timers_set += 1  # reserved before any await: a response's tool calls run in parallel
    soon = datetime.now(UTC) + UNCAPPED_WITHIN
    try:
        # Count, then insert: two runs at once can overshoot the cap by a timer or two, which
        # is harmless (it bounds the list, not spend: each run is a click under the limits).
        if (
            due > soon
            and await deps.db.count_live_timers(due_after=soon) >= deps.max_pending_timers
        ):
            deps.timers_set -= 1
            return "Not scheduled: the app's timer list is full right now. Tell the user."
        timer_id = await deps.db.create_timer(
            deps.chat_id,
            run_id=deps.run_id,
            label=label,
            prompt=prompt,
            due_at=due,
            new_chat=new_chat,
        )
    except DatabaseUnavailableError:
        deps.timers_set -= 1
        return "Not scheduled: the timer couldn't be saved right now. Tell the user."
    await deps.emit(
        "timer",
        {
            "timer_id": str(timer_id),
            "label": label,
            "prompt": prompt,
            "due_at": due.isoformat(),
            "new_chat": new_chat,
        },
    )
    return (
        f"Timer set: {label}, due {local_text(due, deps.tz)}. The user sees it under the bell "
        "and can run it then or earlier."
    )


async def offer_schedule_timer(
    ctx: RunContext[MainDeps], tool_def: ToolDefinition
) -> ToolDefinition | None:
    deps = ctx.deps
    return tool_def if deps.db is not None and deps.chat_id is not None else None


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
    agent.tool(update_brief)
    agent.tool(prepare=offer_lead_finder)(lead_finder)
    agent.tool(prepare=offer_competitor_analyst)(competitor_analyst)
    agent.tool(prepare=offer_emailer)(emailer)
    agent.tool(prepare=offer_schedule_timer)(schedule_timer)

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
