import socket
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.config import Settings
from app.db import Database
from app.main import FRIENDLY_ERROR, create_app
from tests.fake_tavily import FAKE_TAVILY_KEY

ORIGIN = "http://localhost:5173"


def test_health_ok(settings: Settings) -> None:
    client = TestClient(create_app(settings))
    response = client.get("/health")
    assert response.status_code == 200
    # Migrations haven't run (no lifespan here), so the database is still "pending".
    assert response.json() == {
        "status": "ok",
        "commit": "dev",
        "db": "pending",
        "llm": "configured",
        "search": "missing",
        "leads": "missing",
    }


def test_search_key_turns_on_web_search(settings: Settings) -> None:
    assert create_app(settings).state.engine.search is None
    with_key = settings.model_copy(update={"tavily_api_key": SecretStr(FAKE_TAVILY_KEY)})
    app = create_app(with_key)
    search = app.state.engine.search
    assert search is not None
    assert (search.max_per_run, search.per_day) == (4, 120)
    assert TestClient(app).get("/health").json()["search"] == "configured"


def test_health_reports_missing_configuration() -> None:
    client = TestClient(create_app(Settings(_env_file=None)))
    body = client.get("/health").json()
    assert (body["db"], body["llm"]) == ("unconfigured", "missing")


def test_health_answers_head(settings: Settings) -> None:
    assert TestClient(create_app(settings)).head("/health").status_code == 200


def test_health_touches_no_network(settings: Settings, monkeypatch: pytest.MonkeyPatch) -> None:
    """/health must never reach the database or the LLM (D-017, D-019)."""

    def refuse(*_: Any, **__: Any) -> None:
        raise AssertionError("/health touched the database")

    real_connect = socket.socket.connect

    def refuse_remote(sock: socket.socket, address: Any) -> None:
        # Loopback is allowed: Windows' event loop connects a local socket pair at start-up.
        if isinstance(address, tuple) and address[0] in ("127.0.0.1", "::1"):
            real_connect(sock, address)
            return
        raise AssertionError(f"/health opened a network connection to {address!r}")

    # libpq opens its sockets in C, so the database is guarded at its own connector.
    monkeypatch.setattr(Database, "_connect", refuse)
    monkeypatch.setattr(socket.socket, "connect", refuse_remote)
    client = TestClient(create_app(settings))
    assert client.get("/health").status_code == 200


def test_cors_origins_ignore_trailing_slash() -> None:
    settings = Settings(_env_file=None, frontend_origins="https://a.example/, https://b.example")
    assert settings.cors_origins == ["https://a.example", "https://b.example"]


def test_secret_values_skip_local_test_database_and_short_values() -> None:
    settings = Settings(
        _env_file=None,
        litellm_api_key="abc",  # too short to redact safely
        test_database_url="postgresql://postgres:postgres@localhost/asdr_test",
    )
    assert settings.secret_values() == []


def test_unhandled_error_is_friendly_and_keeps_cors(settings: Settings) -> None:
    app = create_app(settings)

    @app.get("/boom")
    async def boom() -> None:
        raise RuntimeError("internal detail that must not leak")

    client = TestClient(app, raise_server_exceptions=False)
    response = client.get("/boom", headers={"Origin": ORIGIN})
    assert response.status_code == 500
    assert response.json() == {"error": FRIENDLY_ERROR}
    assert "internal detail" not in response.text
    assert response.headers["access-control-allow-origin"] == ORIGIN


def test_cors_rejects_foreign_origin(settings: Settings) -> None:
    client = TestClient(create_app(settings))
    response = client.get("/health", headers={"Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in response.headers


def test_docs_off_in_production(settings: Settings) -> None:
    prod = settings.model_copy(update={"app_env": "production"})
    client = TestClient(create_app(prod))
    assert client.get("/docs").status_code == 404
    assert client.get("/openapi.json").status_code == 404


def test_docs_on_in_development(settings: Settings) -> None:
    client = TestClient(create_app(settings))
    assert client.get("/openapi.json").status_code == 200
