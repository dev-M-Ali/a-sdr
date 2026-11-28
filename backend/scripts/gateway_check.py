"""Live gateway checks (M0-T4). Opt-in: spends a few cents of the LiteLLM budget (D-022).

Run from backend/:  uv run python scripts/gateway_check.py [--rate-limit]

Reads LITELLM_BASE_URL and LITELLM_API_KEY by name and never prints them. Every error message is
redacted before printing. Prints spend figures, token counts and outcomes only.
"""

import argparse
import asyncio
import json
import re
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # make `app` importable

import anthropic
import httpx2
from pydantic import BaseModel
from pydantic_ai import Agent
from pydantic_ai.messages import ModelResponse, ThinkingPart, ToolCallPart
from pydantic_ai.models.anthropic import AnthropicModelSettings

from app.config import ModelAlias, Settings, get_settings
from app.llm import HAIKU, SONNET, classify_llm_error, gateway_base_url, get_model
from app.log_setup import redact

_LONG_HEX = re.compile(r"\b[0-9a-f]{32,}\b")


class Capital(BaseModel):
    city: str


def _safe(text: str, settings: Settings) -> str:
    return _LONG_HEX.sub("[hex]", redact(text, settings.secret_values()))[:300]


def _error(exc: BaseException, settings: Settings) -> dict[str, str]:
    return {
        "error": type(exc).__name__,
        "kind": classify_llm_error(exc),
        "message": _safe(str(exc), settings),
    }


async def key_spend(settings: Settings) -> dict[str, Any]:
    assert settings.litellm_base_url and settings.litellm_api_key
    url = gateway_base_url(settings.litellm_base_url.get_secret_value()) + "/key/info"
    headers = {"Authorization": f"Bearer {settings.litellm_api_key.get_secret_value()}"}
    try:
        async with httpx2.AsyncClient(timeout=20) as client:
            response = await client.get(url, headers=headers)
    except Exception as exc:
        return _error(exc, settings)
    if response.status_code != 200:
        return {"unavailable": f"HTTP {response.status_code}"}
    info = response.json().get("info", {})
    return {"spend": info.get("spend"), "max_budget": info.get("max_budget")}


async def round_trip(alias: ModelAlias, settings: Settings) -> dict[str, Any]:
    """One tool call, then validated structured output (the app's default: an output tool);
    thinking blocks go back unchanged."""
    agent = Agent(
        get_model(alias),
        output_type=Capital,
        name="gateway_check",
        instructions="Use the capital_lookup tool, then answer. Keep it short.",
    )

    @agent.tool_plain
    def capital_lookup(country: str) -> str:
        """Look up a country's capital city in the reference table."""
        return {"pakistan": "Islamabad"}.get(country.strip().lower(), "unknown")

    try:
        result = await agent.run(
            "What is the capital of Pakistan?",
            model_settings=AnthropicModelSettings(anthropic_effort="low"),
        )
    except Exception as exc:
        return _error(exc, settings)
    responses = [m for m in result.all_messages() if isinstance(m, ModelResponse)]
    parts = [p for r in responses for p in r.parts]
    usage = result.usage
    return {
        "output": result.output.model_dump(),
        "tool_called": any(
            isinstance(p, ToolCallPart) and p.tool_name == "capital_lookup" for p in parts
        ),
        "thinking_blocks": sum(isinstance(p, ThinkingPart) for p in parts),
        "requests": usage.requests,
        "input_tokens": usage.input_tokens,
        "output_tokens": usage.output_tokens,
        "model": result.response.model_name,  # non-streamed: the alias, never the AWS id
    }


async def cache_check(settings: Settings) -> dict[str, Any]:
    """Two identical Haiku calls with a ~13k-token cached system prefix (well above the minimum)."""
    prefix = "\n".join(
        f"Reference note {i}: the fictional company Example Widgets sells widget model W-{i} "
        f"in size {i % 7} and colour code C{i % 11}, shipped from warehouse {i % 5}."
        for i in range(260)
    )
    agent = Agent(get_model(HAIKU), instructions=prefix, name="cache_check")
    model_settings = AnthropicModelSettings(
        anthropic_cache_instructions=True, max_tokens=512, anthropic_effort="low"
    )
    runs = []
    for _ in range(2):
        try:
            result = await agent.run(
                "Reply with the single word OK.", model_settings=model_settings
            )
        except Exception as exc:
            return _error(exc, settings)
        usage = result.usage
        runs.append(
            {
                "input_tokens": usage.input_tokens,
                "cache_write_tokens": usage.cache_write_tokens,
                "cache_read_tokens": usage.cache_read_tokens,
            }
        )
    return {"runs": runs}


async def rate_limit_burst(settings: Settings, calls: int = 65) -> dict[str, Any]:
    """Fires more requests than the 60/min limit with no retries, to see the 429's shape."""
    assert settings.litellm_base_url and settings.litellm_api_key
    client = anthropic.AsyncAnthropic(
        base_url=gateway_base_url(settings.litellm_base_url.get_secret_value()),
        api_key=settings.litellm_api_key.get_secret_value(),
        max_retries=0,
        timeout=60,
    )
    shown_headers = (
        "retry-after",
        "retry-after-ms",
        "x-ratelimit-limit-requests",
        "x-ratelimit-remaining-requests",
    )

    async def one() -> dict[str, Any]:
        try:
            await client.messages.create(
                model=HAIKU,
                max_tokens=16,
                messages=[{"role": "user", "content": "Say hi."}],
                extra_body={"output_config": {"effort": "low"}},
            )
            return {"status": 200}
        except anthropic.APIStatusError as exc:
            headers = {h: exc.response.headers.get(h) for h in shown_headers}
            return {
                "status": exc.status_code,
                "headers": {k: v for k, v in headers.items() if v is not None},
                "body": _safe(exc.response.text, settings),
            }
        except Exception as exc:
            return _error(exc, settings)

    results = await asyncio.gather(*(one() for _ in range(calls)))
    counts: dict[str, int] = {}
    for r in results:
        key = str(r.get("status", r.get("error")))
        counts[key] = counts.get(key, 0) + 1
    first_error = next((r for r in results if r.get("status") != 200), None)
    await client.close()
    return {"calls": calls, "status_counts": counts, "first_non_200": first_error}


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--rate-limit", action="store_true", help="also run the 429 burst")
    args = parser.parse_args()
    settings = get_settings()
    if not (settings.litellm_base_url and settings.litellm_api_key):
        sys.exit("Set LITELLM_BASE_URL and LITELLM_API_KEY (in .env.local) first.")

    report: dict[str, Any] = {"spend_before": await key_spend(settings)}
    for alias in (HAIKU, SONNET):
        report[f"round_trip_{alias}"] = await round_trip(alias, settings)
    report["cache_haiku"] = await cache_check(settings)
    if args.rate_limit:
        report["rate_limit_burst"] = await rate_limit_burst(settings)
    report["spend_after"] = await key_spend(settings)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
