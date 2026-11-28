import socket
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import FRIENDLY_ERROR, create_app

ORIGIN = "http://localhost:5173"


def test_health_ok(settings: Settings) -> None:
    client = TestClient(create_app(settings))
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "commit": "dev"}


def test_health_touches_no_network(settings: Settings, monkeypatch: pytest.MonkeyPatch) -> None:
    """/health must never reach the database or the LLM (D-017, D-019)."""

    real_connect = socket.socket.connect

    def refuse_remote(sock: socket.socket, address: Any) -> None:
        # Loopback is allowed: Windows' event loop connects a local socket pair at start-up.
        if isinstance(address, tuple) and address[0] in ("127.0.0.1", "::1"):
            real_connect(sock, address)
            return
        raise AssertionError(f"/health opened a network connection to {address!r}")

    monkeypatch.setattr(socket.socket, "connect", refuse_remote)
    client = TestClient(create_app(settings))
    assert client.get("/health").status_code == 200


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
