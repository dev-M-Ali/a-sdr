"""Pydantic AI models that talk to the organizers' LiteLLM gateway in the Anthropic format.

Rules this module enforces (docs/engineering.md, "Gateway and API rules"; D-015, D-026, D-027):
- Anthropic-format endpoint only: the SDK appends `/v1/messages`, so the base URL loses its `/v1`.
- No forced `tool_choice` on any model (Sonnet 5.5 rejects it with a 400).
- Every call sets `max_tokens` and `effort`; no temperature, top_p or top_k.
- One retry layer, here: the SDK's own retries are off.
"""

import asyncio
import logging
import os
import random
import re
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from functools import lru_cache
from typing import Final, Literal

import httpx2
from anthropic import AsyncAnthropic
from pydantic_ai import AgentRunResult
from pydantic_ai.exceptions import ModelAPIError, ModelHTTPError
from pydantic_ai.models.anthropic import AnthropicModel, AnthropicModelSettings
from pydantic_ai.profiles import ModelProfile, merge_profile
from pydantic_ai.providers.anthropic import AnthropicProvider

from app.config import ModelAlias, Settings, get_settings

logger = logging.getLogger("app.llm")

# Pydantic AI prints an advert banner on first use unless observability is set up.
os.environ.setdefault("PYDANTIC_AI_NO_BANNER", "1")

SONNET: Final[ModelAlias] = "claude-sonnet-5-5"  # the main agent's default (D-027)
HAIKU: Final[ModelAlias] = "claude-haiku"  # every subagent's default (D-027)

# Gateway names -> the Anthropic model each one is, for Pydantic AI's per-model behaviour.
# `claude-haiku` is a gateway alias Pydantic AI doesn't recognise; without this it would get
# generic defaults (no adaptive thinking, no effort, forced tool choice allowed).
_CANONICAL: Final[dict[ModelAlias, str]] = {
    SONNET: "claude-sonnet-5-5",
    HAIKU: "claude-haiku-5-5",
}

DEFAULT_SETTINGS: Final[dict[ModelAlias, AnthropicModelSettings]] = {
    SONNET: AnthropicModelSettings(max_tokens=16_000, anthropic_effort="medium"),
    HAIKU: AnthropicModelSettings(max_tokens=8_000, anthropic_effort="low"),
}

REQUEST_TIMEOUT_S: Final = 90.0
RETRY_STATUSES: Final = frozenset({429, 500, 502, 503, 504, 529})
MAX_ATTEMPTS: Final = 3
MAX_RETRY_WAIT_S: Final = 20.0


class LLMNotConfiguredError(RuntimeError):
    """The gateway env vars are missing. The message names them, never their values."""


def gateway_base_url(raw: str) -> str:
    """`LITELLM_BASE_URL` ends in `/v1` (OpenAI style); the Anthropic SDK adds `/v1/messages`."""
    url = raw.strip().rstrip("/")
    return url.removesuffix("/v1")


# LiteLLM's budget-exceeded markers. A bare "budget" would also match Anthropic errors about
# `thinking.budget_tokens` or `task_budget`, and show a false "budget exhausted" state.
_BUDGET_MARKERS = ("budget_exceeded", "exceededbudget", "budget has been exceeded", "over budget")


def _is_budget_error(text: str) -> bool:
    lowered = text.lower()
    return any(marker in lowered for marker in _BUDGET_MARKERS)


_RESETS_AT = re.compile(rb"resets at: (\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}) UTC")


def _retry_after_seconds(headers: httpx2.Headers, body: bytes) -> float | None:
    """The wait the gateway asks for. LiteLLM's 429 has no `retry-after` header (gateway check,
    2026-11-28) but says in its body when the limit resets."""
    for name, scale in (("retry-after-ms", 0.001), ("retry-after", 1.0)):
        value = headers.get(name)
        if value is None:
            continue
        try:
            return max(0.0, float(value) * scale)
        except ValueError:
            continue
    match = _RESETS_AT.search(body)
    if match:
        reset = datetime.strptime(match.group(1).decode(), "%Y-%m-%d %H:%M:%S").replace(tzinfo=UTC)
        return max(0.0, (reset - datetime.now(UTC)).total_seconds() + 0.5)
    return None


class RetryTransport(httpx2.AsyncBaseTransport):
    """Retries rate limits and server errors with jittered backoff, honouring the gateway's
    wait hint. Never retried: budget errors (they won't succeed until the budget changes) and
    waits longer than `max_wait` (the caller gets the error at once and can say "busy")."""

    def __init__(
        self,
        wrapped: httpx2.AsyncBaseTransport,
        *,
        attempts: int = MAX_ATTEMPTS,
        max_wait: float = MAX_RETRY_WAIT_S,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        self.wrapped = wrapped
        self.attempts = attempts
        self.max_wait = max_wait
        self.sleep = sleep

    def _wait(self, attempt: int, headers: httpx2.Headers, body: bytes = b"") -> float | None:
        """Seconds to wait before the next try, or None when the hint exceeds `max_wait`."""
        hinted = _retry_after_seconds(headers, body)
        if hinted is not None:
            if hinted > self.max_wait:
                return None
            # Jitter, so concurrent runs that hit the same limit don't all retry at once.
            return min(hinted + random.random(), self.max_wait)  # noqa: S311
        backoff = min(2.0**attempt, self.max_wait)
        return backoff * (0.5 + random.random() / 2)  # noqa: S311

    async def handle_async_request(self, request: httpx2.Request) -> httpx2.Response:
        for attempt in range(1, self.attempts + 1):
            try:
                response = await self.wrapped.handle_async_request(request)
            except httpx2.ConnectError:
                # The request never reached the gateway, so a retry costs nothing.
                if attempt == self.attempts:
                    raise
                await self.sleep(self._wait(attempt, httpx2.Headers()) or 0.0)
                continue
            if response.status_code not in RETRY_STATUSES or attempt == self.attempts:
                return response
            body = await response.aread()
            wait = self._wait(attempt, response.headers, body)
            if wait is None or _is_budget_error(body.decode("utf-8", errors="replace")):
                return response
            await response.aclose()
            logger.warning(
                "LLM gateway returned %s; retry %s/%s in %.1fs",
                response.status_code,
                attempt,
                self.attempts - 1,
                wait,
            )
            await self.sleep(wait)
        raise AssertionError("unreachable")  # pragma: no cover

    async def aclose(self) -> None:
        await self.wrapped.aclose()


def build_client(
    settings: Settings, *, transport: httpx2.AsyncBaseTransport | None = None
) -> AsyncAnthropic:
    if settings.litellm_base_url is None or settings.litellm_api_key is None:
        raise LLMNotConfiguredError("Set LITELLM_BASE_URL and LITELLM_API_KEY to use the LLM.")
    http_client = httpx2.AsyncClient(
        transport=RetryTransport(transport or httpx2.AsyncHTTPTransport()),
        timeout=REQUEST_TIMEOUT_S,
    )
    return AsyncAnthropic(
        base_url=gateway_base_url(settings.litellm_base_url.get_secret_value()),
        api_key=settings.litellm_api_key.get_secret_value(),
        max_retries=0,
        timeout=REQUEST_TIMEOUT_S,
        http_client=http_client,
    )


@lru_cache
def _shared_client() -> AsyncAnthropic:
    return build_client(get_settings())


def model_profile(alias: ModelAlias) -> ModelProfile:
    return merge_profile(
        AnthropicProvider.model_profile(_CANONICAL[alias]),
        ModelProfile(
            # Never force a tool call (engineering.md): output tools use `tool_choice: auto`.
            supports_forced_tool_choice=False,
            # Structured output uses an output tool, not native JSON (`output_config.format`): the
            # 2026-11-28 gateway check found native JSON failing validation on Haiku, while tool
            # output worked on both models (hackathon.md, gateway test results).
            supports_json_schema_output=False,
        ),
    )


def get_model(alias: ModelAlias, *, client: AsyncAnthropic | None = None) -> AnthropicModel:
    """A Pydantic AI model for one gateway alias, with its profile and default settings."""
    return AnthropicModel(
        alias,
        provider=AnthropicProvider(anthropic_client=client or _shared_client()),
        profile=model_profile(alias),
        settings=DEFAULT_SETTINGS[alias],
    )


def main_agent_model(
    settings: Settings | None = None, *, client: AsyncAnthropic | None = None
) -> AnthropicModel:
    """The main agent's model, from `MODEL_MAIN_AGENT` (default Sonnet, D-027/D-032)."""
    return get_model((settings or get_settings()).model_main_agent, client=client)


def subagent_model(
    override: ModelAlias | None = None,
    settings: Settings | None = None,
    *,
    client: AsyncAnthropic | None = None,
) -> AnthropicModel:
    """A subagent's model: its own `MODEL_<AGENT>` setting when set (pass it as `override`),
    else `MODEL_SUBAGENTS` (default Haiku, D-027/D-032)."""
    return get_model(override or (settings or get_settings()).model_subagents, client=client)


async def budget_left(settings: Settings) -> float | None:
    """The key's remaining budget in USD, from LiteLLM's `/key/info` (no LLM call, no spend).
    None when it can't be read."""
    if settings.litellm_base_url is None or settings.litellm_api_key is None:
        return None
    url = gateway_base_url(settings.litellm_base_url.get_secret_value()) + "/key/info"
    headers = {"Authorization": f"Bearer {settings.litellm_api_key.get_secret_value()}"}
    try:
        async with httpx2.AsyncClient(timeout=10) as client:
            response = await client.get(url, headers=headers)
        if response.status_code != 200:
            return None
        info = response.json().get("info", {})
        return float(info["max_budget"]) - float(info["spend"])
    except httpx2.HTTPError, ValueError, KeyError, TypeError:
        return None


LLMErrorKind = Literal["budget", "rate_limit", "unavailable", "other"]


def classify_llm_error(exc: BaseException) -> LLMErrorKind:
    """Maps a failed call to the friendly state the UI shows. Budget errors are fatal."""
    if isinstance(exc, ModelHTTPError):
        if _is_budget_error(f"{exc.message} {exc.body or ''}"):
            return "budget"
        if exc.status_code == 429:
            return "rate_limit"
        if exc.status_code >= 500:
            return "unavailable"
        return "other"
    if isinstance(exc, ModelAPIError):
        return "unavailable"
    return "other"


def log_run(agent_name: str, result: AgentRunResult[object]) -> None:
    """Server log of the model and usage for a finished, non-streamed run (engineering.md).
    Streamed responses report an internal AWS model id: never pass those on."""
    usage = result.usage
    logger.info(
        "agent=%s model=%s requests=%s input_tokens=%s output_tokens=%s",
        agent_name,
        result.response.model_name,
        usage.requests,
        usage.input_tokens,
        usage.output_tokens,
    )
