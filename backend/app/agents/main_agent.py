"""The main agent, A-SDR (contract: docs/agents/main-agent.md; plan: M1).

One Pydantic AI agent. Code enforces the limits (engineering.md, Caps): the request and token caps
are passed at run time (`USAGE_LIMITS`); this module withdraws the tools on the last allowed
request, near the deadline or after repeated tool failures, so the model writes its answer
instead of failing after spending; and it turns a `max_tokens` or refusal stop into a failure.
"""

import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Final, Literal

from pydantic import BaseModel
from pydantic_ai import Agent, RunContext
from pydantic_ai.capabilities import AbstractCapability
from pydantic_ai.messages import ModelResponse
from pydantic_ai.models import Model, ModelRequestContext
from pydantic_ai.models.anthropic import AnthropicModelSettings
from pydantic_ai.output import ToolOutput
from pydantic_ai.tools import ToolDefinition
from pydantic_ai.usage import UsageLimits

from app.agents.brief import ProspectBrief
from app.tools.web_search import Emit, Source, WebSearch, offer_web_search, web_search

_HERE = Path(__file__).resolve().parent
PROMPT: Final = (_HERE / "prompts" / "main_agent.md").read_text(encoding="utf-8")
SSI_PROFILE: Final = (_HERE / "ssi_profile.md").read_text(encoding="utf-8")
INSTRUCTIONS: Final = f"{PROMPT.strip()}\n\n<ssi_profile>\n{SSI_PROFILE.strip()}\n</ssi_profile>"

BRIEF_TOOL: Final = "write_brief"
REQUEST_LIMIT: Final = 8
USAGE_LIMITS: Final = UsageLimits(request_limit=REQUEST_LIMIT, total_tokens_limit=150_000)
MAX_TOKENS: Final = 12_000
WITHDRAW_TOOLS_BELOW_S: Final = 60.0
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
    sources: dict[str, Source] = field(default_factory=dict)
    plan: list[dict[str, str]] = field(default_factory=list)  # the last plan shown
    searches: int = 0
    consecutive_tool_failures: int = 0

    def remaining(self) -> float:
        return self.deadline - time.monotonic()


class ModelStoppedError(RuntimeError):
    """The model stopped on `max_tokens` or refused: a failed run (engineering.md)."""

    def __init__(self, kind: Literal["max_tokens", "refusal"]) -> None:
        super().__init__(kind)
        self.kind = kind


@dataclass
class RunGuard(AbstractCapability[MainDeps]):
    """Withdraws the tools when the model must answer now, and fails bad stops."""

    @classmethod
    def get_serialization_name(cls) -> str | None:
        return None

    async def prepare_tools(
        self, ctx: RunContext[MainDeps], tool_defs: list[ToolDefinition]
    ) -> list[ToolDefinition]:
        deps = ctx.deps
        if (
            ctx.usage.requests >= REQUEST_LIMIT - 1
            or deps.remaining() < WITHDRAW_TOOLS_BELOW_S
            or deps.consecutive_tool_failures >= MAX_CONSECUTIVE_TOOL_FAILURES
        ):
            return []
        return tool_defs

    async def after_model_request(
        self,
        ctx: RunContext[MainDeps],
        *,
        request_context: ModelRequestContext,
        response: ModelResponse,
    ) -> ModelResponse:
        if response.finish_reason == "length":
            raise ModelStoppedError("max_tokens")
        if response.finish_reason == "content_filter":
            raise ModelStoppedError("refusal")
        return response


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


def build_main_agent(model: Model) -> Agent[MainDeps, ProspectBrief | str]:
    agent: Agent[MainDeps, ProspectBrief | str] = Agent(
        model,
        name="main_agent",
        deps_type=MainDeps,
        output_type=[
            ToolOutput(
                ProspectBrief,
                name=BRIEF_TOOL,
                description="Return the prospect brief for a research request.",
            ),
            str,
        ],
        instructions=INSTRUCTIONS,
        model_settings=_model_settings,
        capabilities=[RunGuard()],
    )
    agent.tool(plan_update)
    agent.tool(prepare=offer_web_search)(web_search)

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
