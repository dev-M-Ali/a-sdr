import io
import logging
from collections.abc import Iterator

import pytest

from app.config import Settings
from app.log_setup import REDACTED, install_redaction
from tests.conftest import FAKE_BASE_URL, FAKE_DB_URL, FAKE_KEY


@pytest.fixture
def captured() -> Iterator[io.StringIO]:
    """A root handler and a non-propagating uvicorn handler, like uvicorn's own config."""
    buffer = io.StringIO()
    root_handler = logging.StreamHandler(buffer)
    uvicorn_handler = logging.StreamHandler(buffer)
    uvicorn_logger = logging.getLogger("uvicorn.error")
    logging.getLogger().addHandler(root_handler)
    uvicorn_logger.addHandler(uvicorn_handler)
    old_propagate = uvicorn_logger.propagate
    uvicorn_logger.propagate = False
    yield buffer
    logging.getLogger().removeHandler(root_handler)
    uvicorn_logger.removeHandler(uvicorn_handler)
    uvicorn_logger.propagate = old_propagate


def test_secrets_redacted_everywhere(settings: Settings, captured: io.StringIO) -> None:
    install_redaction(settings.secret_values())
    logging.getLogger("app").error("key=%s url=%s", FAKE_KEY, FAKE_BASE_URL)
    logging.getLogger("httpx").warning("HTTP Request: POST %s/messages", FAKE_BASE_URL)
    logging.getLogger("uvicorn.error").error("db %s", FAKE_DB_URL)
    try:
        raise ConnectionError(f"cannot reach {FAKE_DB_URL}")
    except ConnectionError:
        logging.getLogger("app").exception("traceback test")

    output = captured.getvalue()
    for secret in (FAKE_KEY, FAKE_BASE_URL, FAKE_DB_URL, "fake-db-password-42", "gateway.example"):
        assert secret not in output
    assert output.count(REDACTED) >= 5


def test_httpx_info_is_silenced(settings: Settings) -> None:
    install_redaction(settings.secret_values())
    assert not logging.getLogger("httpx").isEnabledFor(logging.INFO)
    assert not logging.getLogger("anthropic").isEnabledFor(logging.INFO)


def test_settings_repr_hides_secrets(settings: Settings) -> None:
    text = repr(settings)
    assert FAKE_KEY not in text
    assert "fake-db-password-42" not in text
