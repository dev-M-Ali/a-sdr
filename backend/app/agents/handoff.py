"""The handoff pattern: the main agent calls a subagent as a tool (D-018).

Contract: docs/agents/README.md, "Handoff pattern". The main agent fills a typed job with only
what it must choose; code loads what the subagent needs (never the main agent's paraphrase),
runs it with its own limits, and returns a typed result. This module holds what every
subagent shares: the result type, the per-run caps, the public events and the error mapping.
"""

import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any, Final, Literal

from pydantic import BaseModel
from pydantic_ai import RunContext
from pydantic_ai.capabilities import AbstractCapability
from pydantic_ai.exceptions import ModelAPIError
from pydantic_ai.messages import ModelResponse
from pydantic_ai.models import ModelRequestContext
from pydantic_ai.usage import RunUsage

from app.llm import classify_llm_error

logger = logging.getLogger("app.agents.handoff")

Emit = Callable[[str, dict[str, Any]], Awaitable[object]]
Status = Literal["done", "needs_input", "failed"]

MAX_JOB_SUMMARY: Final = 120
MAX_RESULT_SUMMARY: Final = 200


class ModelStoppedError(RuntimeError):
    """The model stopped on `max_tokens` or refused (engineering.md, Gateway and API rules)."""

    def __init__(self, kind: Literal["max_tokens", "refusal"]) -> None:
        super().__init__(kind)
        self.kind = kind


@dataclass
class StopGuard(AbstractCapability[Any]):
    """Turns a `max_tokens` or refusal stop into `ModelStoppedError`, for any agent."""

    @classmethod
    def get_serialization_name(cls) -> str | None:
        return None

    async def after_model_request(
        self,
        ctx: RunContext[Any],
        *,
        request_context: ModelRequestContext,
        response: ModelResponse,
    ) -> ModelResponse:
        if response.finish_reason == "length":
            raise ModelStoppedError("max_tokens")
        if response.finish_reason == "content_filter":
            raise ModelStoppedError("refusal")
        return response


class HandoffResult(BaseModel):
    """What a subagent returns to the main agent."""

    status: Status
    summary: str
    ref: int | None = None  # the artifact's `run_history` row id
    gaps: list[str] = []  # what is missing and why; never which agent should supply it

    def for_model(self) -> str:
        lines = [f"status: {self.status}", f"summary: {self.summary}"]
        if self.gaps:
            lines.append("missing: " + "; ".join(self.gaps))
        return "\n".join(lines)


@dataclass
class Handoffs:
    """A run's subagent caps and usage, shared by every subagent call in the run."""

    max_calls: int
    max_gap_rounds: int
    calls: int = 0
    gap_rounds: int = 0
    waiting_for_input: set[str] = field(default_factory=set)  # last result was needs_input
    usage: RunUsage = field(default_factory=RunUsage)  # added to the run's recorded usage


def _short(text: str, limit: int) -> str:
    text = " ".join(text.split())
    return text if len(text) <= limit else f"{text[: limit - 1].rstrip()}…"


def _is_fatal(exc: BaseException) -> bool:
    """A budget error ends the whole run, as in M1; anything else is a failed handoff."""
    return isinstance(exc, ModelAPIError) and classify_llm_error(exc) == "budget"


async def hand_off(
    handoffs: Handoffs,
    emit: Emit,
    *,
    agent: str,
    call_id: str,
    summary: str,
    work: Callable[[RunUsage], Awaitable[HandoffResult]],
) -> HandoffResult:
    """Runs one subagent call: caps, public events, usage and error mapping.

    `work` gets a fresh `RunUsage` to pass to the subagent's `agent.run(usage=...)`, so the
    subagent's own `UsageLimits` apply to it alone and never to the main agent's requests.
    """
    gap_round = agent in handoffs.waiting_for_input
    if handoffs.calls >= handoffs.max_calls or (
        gap_round and handoffs.gap_rounds >= handoffs.max_gap_rounds
    ):
        return HandoffResult(
            status="failed",
            summary="Limit reached: no more subagent calls in this run. Tell the user.",
        )
    handoffs.calls += 1
    if gap_round:
        handoffs.gap_rounds += 1

    await emit(
        "handoff_started",
        {"call_id": call_id, "agent": agent, "summary": _short(summary, MAX_JOB_SUMMARY)},
    )
    usage = RunUsage()
    try:
        result = await work(usage)
    except Exception as exc:
        if _is_fatal(exc):
            await emit(
                "handoff_finished",
                {"call_id": call_id, "agent": agent, "status": "failed", "summary": "Stopped"},
            )
            raise
        logger.warning("Handoff to %s failed: %s", agent, type(exc).__name__)
        result = HandoffResult(
            status="failed",
            summary=f"The {agent} couldn't finish this time. Tell the user to try again.",
        )
    finally:
        handoffs.usage.incr(usage)

    if result.status == "needs_input":
        handoffs.waiting_for_input.add(agent)
    else:
        handoffs.waiting_for_input.discard(agent)
    await emit(
        "handoff_finished",
        {
            "call_id": call_id,
            "agent": agent,
            "status": "ok" if result.status == "done" else result.status,
            "summary": _short(result.summary, MAX_RESULT_SUMMARY),
        },
    )
    return result
