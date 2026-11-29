"""Settings, read from env vars and, locally, the repo-root `.env.local`.

Secret values are `SecretStr`, so they never show up in reprs, logs or error messages.
"""

import re
from functools import lru_cache
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[2]
_MIN_SECRET_LENGTH = 6

# Key-shaped strings that must never appear in the repo, its history or the frontend bundle.
KEY_PATTERNS: dict[str, re.Pattern[str]] = {
    "sk- key": re.compile(r"\bsk-[A-Za-z0-9_-]{20,}"),
    "Tavily key": re.compile(r"\btvly-[A-Za-z0-9_-]{20,}"),
    "AWS access key id": re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    "private key block": re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
}


# The gateway's model names (its /models list). Haiku 5.5 is `claude-haiku` on the gateway.
ModelAlias = Literal["claude-sonnet-5-5", "claude-haiku"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=REPO_ROOT / ".env.local",
        env_file_encoding="utf-8",
        env_ignore_empty=True,
        extra="ignore",
    )

    app_env: Literal["development", "production"] = "development"
    litellm_base_url: SecretStr | None = None
    litellm_api_key: SecretStr | None = None
    tavily_api_key: SecretStr | None = None
    hunter_api_key: SecretStr | None = None
    database_url: SecretStr | None = None
    test_database_url: SecretStr | None = None
    frontend_origins: str = "http://localhost:5173"
    render_git_commit: str = "dev"
    # Which model each agent uses (D-027, D-032). Each new subagent adds its own optional
    # `model_<agent>` field, which falls back to `model_subagents` when unset.
    model_main_agent: ModelAlias = "claude-sonnet-5-5"
    model_subagents: ModelAlias = "claude-haiku"
    model_emailer: ModelAlias | None = None
    model_lead_finder: ModelAlias | None = None
    model_competitor_analyst: ModelAlias | None = None
    # Run limits (M1 plan, D-040, D-045; docs/agents/main-agent.md). For the visitor, IP and
    # daily limits and the budget floor, 0 turns the limit off. The timeout and the daily caps
    # come from M2-T6's measurements and O-30 (the agent doc's "Budget math"). Every one is an
    # env var, so the host's settings can retune it without a code change.
    run_timeout_s: float = 300.0  # owner, 2026-11-29: room for research, battlecard and email
    runs_per_visitor_per_day: int = 5
    runs_per_ip_per_day: int = 15
    runs_per_day: int = 15
    max_concurrent_runs: int = 3
    budget_floor_usd: float = 1.0
    searches_per_day: int = 120
    max_searches_per_run: int = 4
    # Handoff caps (engineering.md, Caps; the handoff pattern in docs/agents/README.md).
    max_subagent_calls_per_run: int = 6
    max_gap_rounds_per_run: int = 2
    # Lead Finder (M3, D-052; docs/agents/lead-finder.md#guardrails).
    leads_per_company: int = Field(default=1, ge=1, le=5)
    lead_retries: int = Field(default=2, ge=0, le=5)
    lead_lookups_per_day: int = 3
    lead_departments: str = "it,executive"  # Hunter's department filter (owner, 2026-11-29)
    # Off (the default): leads' addresses are stored true and masked in every response (D-050).
    show_full_emails: bool = False
    # Competitor Analyst (M4, D-053): its own searches per call, counted toward the daily cap.
    competitor_searches_per_run: int = 4
    # Timers (M5, D-054): live timers due more than an hour out, for every visitor (sooner ones
    # and expired ones don't count).
    max_pending_timers: int = 100

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @property
    def cors_origins(self) -> list[str]:
        # A pasted trailing slash would never match the browser's Origin header.
        return [o.strip().rstrip("/") for o in self.frontend_origins.split(",") if o.strip()]

    def secret_values(self) -> list[str]:
        """Every secret string that must never reach a log, the repo or the bundle: each
        `SecretStr` setting's value plus the parts errors quote on their own (hosts,
        passwords). New secret settings are covered automatically. The local test database
        is left out: its password (often `postgres`) is no secret and would redact ordinary
        words."""
        values: set[str] = set()
        for name in type(self).model_fields:
            secret = getattr(self, name)
            if name == "test_database_url" or not isinstance(secret, SecretStr):
                continue
            raw = secret.get_secret_value()
            values.add(raw)
            parts = urlsplit(raw)
            if parts.password:
                values.add(parts.password)
            if parts.hostname and parts.hostname not in ("localhost", "127.0.0.1", "::1"):
                values.add(parts.hostname)
        # Shorter strings would match ordinary text.
        return sorted(v for v in values if len(v) >= _MIN_SECRET_LENGTH)


@lru_cache
def get_settings() -> Settings:
    return Settings()
