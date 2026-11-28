"""Settings, read from env vars and, locally, the repo-root `.env.local`.

Secret values are `SecretStr`, so they never show up in reprs, logs or error messages.
"""

from functools import lru_cache
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[2]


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
    database_url: SecretStr | None = None
    test_database_url: SecretStr | None = None
    frontend_origins: str = "http://localhost:5173"
    render_git_commit: str = "dev"

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.frontend_origins.split(",") if o.strip()]

    def secret_values(self) -> list[str]:
        """Every secret string that must never reach a log: full values plus the parts
        that error messages tend to quote on their own (hosts, passwords)."""
        values: list[str] = []
        for secret in (
            self.litellm_api_key,
            self.litellm_base_url,
            self.database_url,
            self.test_database_url,
        ):
            if secret is None:
                continue
            raw = secret.get_secret_value()
            values.append(raw)
            parts = urlsplit(raw)
            if parts.password:
                values.append(parts.password)
        if self.litellm_base_url is not None:
            host = urlsplit(self.litellm_base_url.get_secret_value()).hostname
            if host:
                values.append(host)
        return values


@lru_cache
def get_settings() -> Settings:
    return Settings()
