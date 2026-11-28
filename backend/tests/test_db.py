"""Memory-store tests. Real-database tests use only TEST_DATABASE_URL, on localhost (D-024)."""

import asyncio
from collections.abc import Iterator
from typing import Any
from urllib.parse import urlsplit

import psycopg
import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.config import Settings
from app.db import Database, DatabaseUnavailableError
from app.main import create_app

UNREACHABLE = "postgresql://nobody:nothing@db.example.test/none"
TABLES = ("knowledge", "run_history", "sessions", "schema_migrations")


@pytest.fixture
def outage(monkeypatch: pytest.MonkeyPatch) -> None:
    """Every connection attempt fails at once (a real refused connect takes 10 s on Windows)."""

    def refuse(self: Database) -> Any:
        raise psycopg.OperationalError("simulated outage")

    monkeypatch.setattr(Database, "_connect", refuse)


def _test_database_url() -> str:
    secret = Settings().test_database_url
    if secret is None:
        pytest.skip("TEST_DATABASE_URL is not set (a local Postgres 18 database)")
    url = secret.get_secret_value()
    if urlsplit(url).hostname not in ("localhost", "127.0.0.1", "::1"):
        pytest.fail("TEST_DATABASE_URL must point at localhost; it must never be the live database")
    return url


@pytest.fixture
def test_url() -> Iterator[str]:
    url = _test_database_url()
    with psycopg.connect(url, autocommit=True) as conn:
        # Second guard, on the live connection: the server must be local before anything drops.
        host = conn.info.host
        if not (host in ("localhost", "127.0.0.1", "::1") or host.startswith("/")):
            pytest.fail("Connected to a non-local database server; refusing to drop tables")
        conn.execute("DROP TABLE IF EXISTS " + ", ".join(TABLES) + " CASCADE")
    yield url


# --- no database needed ---


@pytest.mark.anyio
@pytest.mark.usefixtures("outage")
async def test_background_migration_gives_up_quietly() -> None:
    sleeps: list[float] = []

    async def fake_sleep(seconds: float) -> None:
        sleeps.append(seconds)

    db = Database(UNREACHABLE)
    await db.migrate_in_background(attempts=3, first_wait=1.0, sleep=fake_sleep)
    assert not db.ready
    assert sleeps == [1.0, 2.0]


@pytest.mark.anyio
async def test_unconfigured_database_says_so() -> None:
    with pytest.raises(DatabaseUnavailableError, match="DATABASE_URL"):
        await Database(None).list_sessions()


@pytest.mark.usefixtures("outage")
def test_health_stays_up_without_database(settings: Settings) -> None:
    broken = settings.model_copy(update={"database_url": SecretStr(UNREACHABLE)})
    with TestClient(create_app(broken)) as client:  # runs the start-up migration task
        assert client.get("/health").status_code == 200


# --- real database (local Postgres 18) ---


@pytest.mark.anyio
async def test_migrations_are_idempotent(test_url: str) -> None:
    db = Database(test_url)
    await db.ensure_schema()
    assert db.ready
    again = Database(test_url)
    await again.ensure_schema()  # nothing pending: must not fail or re-apply
    with psycopg.connect(test_url) as conn:
        rows = conn.execute("SELECT version FROM schema_migrations").fetchall()
    assert rows == [("001_init",)]


@pytest.mark.anyio
async def test_concurrent_migrations_are_serialised(test_url: str) -> None:
    await asyncio.gather(*(Database(test_url).ensure_schema() for _ in range(3)))
    with psycopg.connect(test_url) as conn:
        count = conn.execute("SELECT count(*) FROM schema_migrations").fetchone()
    assert count == (1,)


@pytest.mark.anyio
async def test_sessions_and_run_history_round_trip(test_url: str) -> None:
    db = Database(test_url)
    session_id = await db.create_session("Find leads for Example Widgets")
    first = await db.append_event(session_id, agent="main", kind="plan", data={"steps": ["a"]})
    second = await db.append_event(session_id, agent="lead_finder", kind="result", data={"n": 3})

    assert [s["id"] for s in await db.list_sessions()] == [session_id]
    events = await db.read_events(session_id)
    assert [(e["id"], e["agent"], e["data"]) for e in events] == [
        (first, "main", {"steps": ["a"]}),
        (second, "lead_finder", {"n": 3}),
    ]
    assert [e["id"] for e in await db.read_events(session_id, after_id=first)] == [second]


@pytest.mark.anyio
async def test_database_down_at_boot_recovers_later(
    test_url: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    db = Database(test_url)
    real_connect = Database._connect
    failures = {"left": 2}

    def flaky_connect(self: Database) -> Any:
        if failures["left"] > 0:
            failures["left"] -= 1
            raise psycopg.OperationalError("simulated outage")
        return real_connect(self)

    monkeypatch.setattr(Database, "_connect", flaky_connect)

    async def no_sleep(_: float) -> None:
        return None

    await db.migrate_in_background(attempts=2, sleep=no_sleep)
    assert not db.ready  # both start-up attempts hit the outage

    session_id = await db.create_session("after the outage")  # first use applies the schema
    assert db.ready
    assert session_id
