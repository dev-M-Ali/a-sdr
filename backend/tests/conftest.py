import pytest
from pydantic_ai import models

from app.config import Settings

# Tests never call the LLM (D-022): any real model request raises.
models.ALLOW_MODEL_REQUESTS = False

# Fake values. Deliberately not shaped like real keys, so the secret scan stays clean.
FAKE_KEY = "fake-gateway-key-0123456789"
FAKE_BASE_URL = "https://gateway.example.test/v1"
FAKE_DB_URL = "postgresql://asdr:fake-db-password-42@db.example.test/asdr"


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
    )
