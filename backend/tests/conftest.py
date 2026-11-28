import pytest
from pydantic_ai import models

from app.config import Settings
from tests.fakes import FAKE_BASE_URL, FAKE_DB_URL, FAKE_KEY

# Tests never call the LLM (D-022): any real model request raises.
models.ALLOW_MODEL_REQUESTS = False


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture
def settings() -> Settings:
    return Settings(
        _env_file=None,
        litellm_api_key=FAKE_KEY,
        litellm_base_url=FAKE_BASE_URL,
        database_url=FAKE_DB_URL,
        # Pinned, so MODEL_* variables in the shell can't change test results.
        model_main_agent="claude-sonnet-5-5",
        model_subagents="claude-haiku",
    )
