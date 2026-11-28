"""Offline tests: they capture the exact request the gateway would receive. No network, no spend."""

import json
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx2
import pytest
from pydantic import BaseModel, ValidationError
from pydantic_ai import Agent, models
from pydantic_ai.exceptions import ModelHTTPError

from app.config import ModelAlias, Settings
from app.llm import (
    HAIKU,
    SONNET,
    LLMNotConfiguredError,
    RetryTransport,
    build_client,
    classify_llm_error,
    gateway_base_url,
    get_model,
    main_agent_model,
    subagent_model,
)
from tests.fakes import FAKE_KEY


class City(BaseModel):
    city: str


def _message(content: list[dict[str, Any]], stop_reason: str) -> dict[str, Any]:
    return {
        "id": "msg_test",
        "type": "message",
        "role": "assistant",
        "model": "claude-haiku",
        "content": content,
        "stop_reason": stop_reason,
        "stop_sequence": None,
        "usage": {"input_tokens": 10, "output_tokens": 5},
    }


class Capture:
    """A fake gateway: records each request and answers with the queued responses."""

    def __init__(self, *responses: httpx2.Response) -> None:
        self.requests: list[httpx2.Request] = []
        self.responses = list(responses)

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(request)
        return self.responses.pop(0)

    def body(self, index: int = 0) -> dict[str, Any]:
        data: dict[str, Any] = json.loads(self.requests[index].content)
        return data


def test_gateway_base_url_strips_v1() -> None:
    assert gateway_base_url("https://gw.example.test/v1") == "https://gw.example.test"
    assert gateway_base_url("https://gw.example.test/v1/") == "https://gw.example.test"
    assert gateway_base_url("https://gw.example.test") == "https://gw.example.test"


def test_missing_config_names_vars_not_values() -> None:
    with pytest.raises(LLMNotConfiguredError, match="LITELLM_BASE_URL"):
        build_client(Settings(_env_file=None))


def test_agent_models_default_to_sonnet_main_and_haiku_subagents(settings: Settings) -> None:
    client = build_client(settings)
    assert main_agent_model(settings, client=client).model_name == SONNET
    assert subagent_model(settings=settings, client=client).model_name == HAIKU
    # A subagent's own MODEL_<AGENT> setting wins over MODEL_SUBAGENTS.
    assert subagent_model(SONNET, settings, client=client).model_name == SONNET


def test_agent_models_come_from_env(monkeypatch: pytest.MonkeyPatch, settings: Settings) -> None:
    monkeypatch.setenv("MODEL_MAIN_AGENT", "claude-haiku")
    monkeypatch.setenv("MODEL_SUBAGENTS", "claude-sonnet-5-5")
    from_env = Settings(_env_file=None)
    client = build_client(settings)
    assert main_agent_model(from_env, client=client).model_name == HAIKU
    assert subagent_model(settings=from_env, client=client).model_name == SONNET


def test_unknown_model_name_is_rejected_by_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    """A typo (or Anthropic's own `claude-haiku-5-5` id) is rejected with a clear error,
    instead of reaching the gateway, which only knows its own names."""
    monkeypatch.setenv("MODEL_SUBAGENTS", "claude-haiku-5-5")
    with pytest.raises(ValidationError, match="model_subagents"):
        Settings(_env_file=None)


OUTPUT_TOOL_CALL = {
    "type": "tool_use",
    "id": "toolu_1",
    "name": "final_result",
    "input": {"city": "Lahore"},
}


@pytest.mark.anyio
@pytest.mark.parametrize("alias", [SONNET, HAIKU])
async def test_request_follows_gateway_rules(
    alias: ModelAlias, settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The mock transport never leaves the process, so model requests are safe here.
    monkeypatch.setattr(models, "ALLOW_MODEL_REQUESTS", True)
    fake = Capture(httpx2.Response(200, json=_message([OUTPUT_TOOL_CALL], "tool_use")))
    client = build_client(settings, transport=httpx2.MockTransport(fake))
    assert client.max_retries == 0  # one retry layer only: ours
    agent = Agent(get_model(alias, client=client), output_type=City, name="test_agent")

    @agent.tool_plain
    def lookup(name: str) -> str:
        """Look something up."""
        return name

    result = await agent.run("Where?")

    assert result.output == City(city="Lahore")
    assert len(fake.requests) == 1
    request = fake.requests[0]
    assert request.url.path == "/v1/messages"
    assert request.url.host == "gateway.example.test"
    sent_keys = {request.headers.get("x-api-key"), request.headers.get("authorization")}
    assert sent_keys & {FAKE_KEY, f"Bearer {FAKE_KEY}"}
    body = fake.body()
    assert body["model"] == alias
    assert body.get("tool_choice", {"type": "auto"})["type"] == "auto"
    assert body.get("thinking", {}).get("type") != "disabled"  # a 400 on Sonnet 5.5
    assert body["output_config"]["effort"] in {"low", "medium", "high"}
    assert body["max_tokens"] > 0
    for banned in ("temperature", "top_p", "top_k"):
        assert banned not in body
    # Structured output goes through an output tool, never native JSON (gateway check 2026-11-28).
    assert {"lookup", "final_result"} <= {tool["name"] for tool in body["tools"]}
    assert "format" not in body["output_config"]


def _transport(*responses: httpx2.Response) -> tuple[Capture, list[float], RetryTransport]:
    fake = Capture(*responses)
    sleeps: list[float] = []

    async def record_sleep(seconds: float) -> None:
        sleeps.append(seconds)

    return fake, sleeps, RetryTransport(httpx2.MockTransport(fake), sleep=record_sleep)


async def _send(transport: RetryTransport) -> httpx2.Response:
    async with httpx2.AsyncClient(transport=transport) as client:
        return await client.post("https://gateway.example.test/v1/messages", json={})


@pytest.mark.anyio
async def test_retry_honours_retry_after_with_jitter() -> None:
    fake, sleeps, transport = _transport(
        httpx2.Response(429, headers={"retry-after": "5"}, json={"error": "slow down"}),
        httpx2.Response(200, json={}),
    )
    response = await _send(transport)
    assert response.status_code == 200
    assert len(fake.requests) == 2
    assert 5.0 <= sleeps[0] <= 6.0


@pytest.mark.anyio
async def test_retry_waits_for_litellm_reset_time() -> None:
    """LiteLLM's 429 has no retry-after header; its body says when the limit resets."""
    reset = (datetime.now(UTC) + timedelta(seconds=5)).strftime("%Y-%m-%d %H:%M:%S")
    message = f"Rate limit exceeded. Limit resets at: {reset} UTC"
    fake, sleeps, transport = _transport(
        httpx2.Response(429, json={"error": {"message": message, "type": "throttling_error"}}),
        httpx2.Response(200, json={}),
    )
    assert (await _send(transport)).status_code == 200
    assert len(fake.requests) == 2
    assert 3.0 < sleeps[0] <= 7.5  # ~5 s to the reset, + 0.5 s margin, + up to 1 s jitter


@pytest.mark.anyio
async def test_retry_gives_up_after_three_attempts() -> None:
    fake, sleeps, transport = _transport(*(httpx2.Response(503, json={}) for _ in range(3)))
    response = await _send(transport)
    assert response.status_code == 503
    assert len(fake.requests) == 3
    assert len(sleeps) == 2
    assert all(0 < s <= 20 for s in sleeps)


@pytest.mark.anyio
async def test_budget_error_is_never_retried() -> None:
    body = {"error": {"message": "Budget has been exceeded! Current cost: 25.01", "code": "429"}}
    fake, sleeps, transport = _transport(httpx2.Response(429, json=body))
    response = await _send(transport)
    assert response.status_code == 429
    assert len(fake.requests) == 1
    assert sleeps == []


@pytest.mark.anyio
async def test_long_waits_return_the_error_at_once() -> None:
    """A wait beyond the cap fails fast, so the UI can say "busy" instead of hanging."""
    fake, sleeps, transport = _transport(httpx2.Response(429, headers={"retry-after": "45"}))
    assert (await _send(transport)).status_code == 429
    assert len(fake.requests) == 1
    assert sleeps == []


@pytest.mark.anyio
async def test_client_errors_are_not_retried() -> None:
    fake, _, transport = _transport(httpx2.Response(400, json={"error": "bad request"}))
    assert (await _send(transport)).status_code == 400
    assert len(fake.requests) == 1


def test_classify_llm_error() -> None:
    budget = ModelHTTPError(400, "claude-haiku", body='{"error": "Budget has been exceeded"}')
    assert classify_llm_error(budget) == "budget"
    assert classify_llm_error(ModelHTTPError(429, "claude-haiku")) == "rate_limit"
    assert classify_llm_error(ModelHTTPError(503, "claude-haiku")) == "unavailable"
    assert classify_llm_error(ModelHTTPError(400, "claude-haiku")) == "other"
    # Anthropic errors about thinking budgets are not the LiteLLM budget running out.
    thinking = ModelHTTPError(
        400, "claude-haiku", body='{"error": "thinking.budget_tokens too low"}'
    )
    assert classify_llm_error(thinking) == "other"
    assert classify_llm_error(ValueError()) == "other"
