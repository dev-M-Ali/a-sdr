"""Memory-store tests. Real-database tests use only TEST_DATABASE_URL, on localhost (D-024)."""

import asyncio
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import urlsplit
from uuid import UUID, uuid4

import psycopg
import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.config import Settings
from app.db import Database, DatabaseUnavailableError
from app.main import create_app

UNREACHABLE = "postgresql://nobody:nothing@db.example.test/none"
TABLES = (
    "knowledge",
    "run_history",
    "runs",
    "sessions",
    "lead_cache",
    "lead_lookups",
    "timers",
    "schema_migrations",
)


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
    assert sorted(rows) == [
        ("001_init",),
        ("002_runs",),
        ("003_leads",),
        ("004_timers",),
        ("005_recorded",),
    ]


@pytest.mark.anyio
async def test_concurrent_migrations_are_serialised(test_url: str) -> None:
    await asyncio.gather(*(Database(test_url).ensure_schema() for _ in range(3)))
    with psycopg.connect(test_url) as conn:
        count = conn.execute("SELECT count(*) FROM schema_migrations").fetchone()
    assert count == (5,)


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
async def test_outbox_lists_email_events_newest_first(test_url: str) -> None:
    db = Database(test_url)
    await db.ensure_schema()
    chat = await db.create_session("outbox")
    for subject in ("First", "Second"):
        await db.append_event(
            chat, agent="main", kind="email", data={"email": {"subject": subject}}
        )
    rows = await db.list_emails(limit=50)
    mine = [r["data"]["email"]["subject"] for r in rows if r["session_id"] == chat]
    assert mine == ["Second", "First"]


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


# --- runs (M1, D-042) ---

INTERRUPTED = "This run was interrupted."


@pytest.mark.anyio
async def test_run_finishes_once(test_url: str) -> None:
    db = Database(test_url)
    chat = await db.create_session("Research Example Co")
    run = await db.create_run(chat, timeout_s=60)

    assert await db.active_run(chat) == run
    assert await db.finish_run(run, status="done", usage={"requests": 2}) is True
    assert await db.finish_run(run, status="failed", usage={}) is False  # already ended
    assert await db.run_status(run) == "done"
    assert await db.active_run(chat) is None


@pytest.mark.anyio
async def test_only_runs_past_their_deadline_are_interrupted(test_url: str) -> None:
    # Two "servers" on one database (dev and prod share it, D-024): neither may end the
    # other's live run, but either may end a run whose deadline has long passed.
    server_a, server_b = Database(test_url), Database(test_url)
    chat = await server_a.create_session("Research Example Co")
    live = await server_a.create_run(chat, timeout_s=60)
    dead = await server_a.create_run(chat, timeout_s=-120)

    assert await server_b.expire_stale_runs(message=INTERRUPTED) == [dead]
    assert await server_b.run_status(live) == "running"
    assert await server_b.run_status(dead) == "interrupted"
    assert await server_a.finish_run(dead, status="done", usage={}) is False

    finished = [e for e in await server_b.read_events(chat) if e["kind"] == "run_finished"]
    assert [(e["run_id"], e["data"]["status"]) for e in finished] == [(dead, "interrupted")]
    assert await server_b.expire_stale_runs(message=INTERRUPTED) == []  # only once


@pytest.mark.anyio
async def test_stale_sweep_can_be_scoped_to_one_chat(test_url: str) -> None:
    db = Database(test_url)
    chat_a, chat_b = await db.create_session("a"), await db.create_session("b")
    dead_a = await db.create_run(chat_a, timeout_s=-120)
    dead_b = await db.create_run(chat_b, timeout_s=-120)

    assert await db.expire_stale_runs(message=INTERRUPTED, session_id=chat_a) == [dead_a]
    assert await db.run_status(dead_b) == "running"


@pytest.mark.anyio
async def test_daily_counts(test_url: str) -> None:
    db = Database(test_url)
    chat = await db.create_session("counts")
    run = await db.create_run(chat, timeout_s=60)
    await db.create_run(chat, timeout_s=60)
    for tool in ("web_search", "web_search", "other_tool"):
        await db.append_event(
            chat, run_id=run, agent="main", kind="tool_started", data={"tool": tool}
        )
    await db.append_event(
        chat, run_id=run, agent="main", kind="tool_finished", data={"tool": "web_search"}
    )

    assert await db.count_runs_since(hours=24) == 2
    assert await db.count_tool_calls_since("web_search", hours=24) == 2


@pytest.mark.anyio
async def test_recent_turns_keep_only_finished_runs(test_url: str) -> None:
    db = Database(test_url)
    chat = await db.create_session("turns")

    async def turn(text: str, status: str) -> None:
        run = await db.create_run(chat, timeout_s=60)
        await db.append_event(
            chat, run_id=run, agent="main", kind="user_message", data={"text": text}
        )
        await db.append_event(chat, run_id=run, agent="main", kind="plan", data={"steps": []})
        await db.append_event(
            chat, run_id=run, agent="main", kind="message", data={"text": f"re {text}"}
        )
        await db.finish_run(run, status=status, usage={})

    await turn("one", "done")
    await turn("two", "failed")
    await turn("three", "done")

    rows = await db.recent_turns(chat, turns=3)
    assert [(r["kind"], r["data"]["text"]) for r in rows] == [
        ("user_message", "one"),
        ("message", "re one"),
        ("user_message", "three"),
        ("message", "re three"),
    ]
    last = await db.recent_turns(chat, turns=1)
    assert [r["data"]["text"] for r in last] == ["three", "re three"]


@pytest.mark.anyio
async def test_lead_cache_round_trip_counts_fresh_calls_and_expires(test_url: str) -> None:
    db = Database(test_url)
    assert await db.get_lead_cache("formlabs.com", max_age_days=30) is None
    contact = {"first_name": "Jane", "email_masked": "j•••@formlabs.com"}
    await db.save_lead_cache("formlabs.com", contacts=[contact], next_offset=1, exhausted=False)
    await db.save_lead_cache(
        "formlabs.com", contacts=[contact, contact], next_offset=2, exhausted=True
    )
    row = await db.get_lead_cache("formlabs.com", max_age_days=30)
    assert row == {"contacts": [contact, contact], "next_offset": 2, "exhausted": True}
    assert await db.count_lead_lookups_since(24) == 2
    with psycopg.connect(test_url, autocommit=True) as conn:
        conn.execute("UPDATE lead_cache SET fetched_at = now() - interval '31 days'")
    assert await db.get_lead_cache("formlabs.com", max_age_days=30) is None


@pytest.mark.anyio
async def test_timers_list_claim_release_and_expiry(test_url: str) -> None:
    """The real SQL behind the FakeDatabase's timers (M5, D-054)."""
    db = Database(test_url)
    chat = await db.create_session("timers")
    now = datetime.now(UTC)

    async def timer(label: str, due: timedelta) -> UUID:
        return await db.create_timer(
            chat, run_id=None, label=label, prompt="p", due_at=now + due, new_chat=False
        )

    due_old = await timer("due old", -timedelta(hours=2))
    due_new = await timer("due new", -timedelta(minutes=5))
    soon = await timer("soon", timedelta(minutes=5))
    later = await timer("later", timedelta(days=2))
    expired = await timer("expired", -timedelta(hours=25))

    listed = await db.list_timers()
    assert [r["label"] for r in listed] == ["due old", "due new", "soon", "later"]
    assert listed[0]["chat_title"] == "timers"
    assert await db.count_live_timers() == 4
    assert (await db.get_timer(expired) or {})["expired"] is True
    assert (await db.get_timer(soon) or {})["expired"] is False

    # First claim wins; an expired timer can't be claimed; a release puts it back.
    assert await db.claim_timer(due_new, chat) is True
    assert await db.claim_timer(due_new, chat) is False
    assert await db.claim_timer(expired, chat) is False
    assert [r["label"] for r in await db.list_timers()][-1] == "due new"  # recently ran, last
    await db.release_timer(due_new, chat)
    assert (await db.get_timer(due_new) or {})["status"] == "pending"
    assert {due_old, later} <= {r["id"] for r in await db.list_timers()}

    # Two servers claiming at once: exactly one wins.
    claims = await asyncio.gather(*(db.claim_timer(due_old, chat) for _ in range(4)))
    assert sorted(claims) == [False, False, False, True]
    # The cap counts only live timers due after the given time (expired and ran ones never).
    assert await db.count_live_timers(due_after=now + timedelta(hours=1)) == 1  # "later"
    assert await db.claim_timer(later, chat) is True  # run early with "Run now"
    assert await db.count_live_timers(due_after=now + timedelta(hours=1)) == 0


@pytest.mark.anyio
async def test_recorded_chats_list_first_refuse_busy_pins_and_unpin(test_url: str) -> None:
    """The real SQL behind the FakeDatabase's recorded run (M6, D-057)."""
    db = Database(test_url)
    recording = await db.create_session("recording")
    newer = await db.create_session("newer")
    assert await db.session_recorded(recording) is False
    assert await db.session_recorded(uuid4()) is None

    assert await db.set_recorded(uuid4(), "x") == "not_found"
    run = await db.create_run(recording, timeout_s=60)
    assert await db.set_recorded(recording, "Demo") == "busy"  # a running run
    assert await db.finish_run(run, status="done", usage={})
    timer = await db.create_timer(
        recording,
        run_id=None,
        label="t",
        prompt="p",
        due_at=datetime.now(UTC) + timedelta(days=1),
        new_chat=False,
    )
    assert await db.set_recorded(recording, "Demo") == "busy"  # a pending timer
    assert await db.claim_timer(timer, recording)
    assert await db.set_recorded(recording, "Demo") == "ok"
    assert await db.session_recorded(recording) is True

    listed = await db.list_sessions(limit=1)  # the limit counts only unrecorded chats
    assert [(r["id"], r["recorded_label"]) for r in listed] == [
        (recording, "Demo"),
        (newer, None),
    ]
    assert await db.set_recorded(recording, None) == "ok"
    assert await db.session_recorded(recording) is False


@pytest.mark.anyio
async def test_reset_keeps_recorded_chats_and_starter_cache(test_url: str) -> None:
    """scripts/reset_db.py (M9, D-057): a dry run deletes nothing; a live run blocks the reset."""
    db = Database(test_url)
    recording = await db.create_session("recording")
    ran_in = await db.create_session("where the recording's timer ran")
    dev = await db.create_session("dev")
    timer = await db.create_timer(
        recording,
        run_id=None,
        label="t",
        prompt="p",
        due_at=datetime.now(UTC) + timedelta(minutes=1),
        new_chat=True,
    )
    assert await db.claim_timer(timer, ran_in)
    assert await db.set_recorded(recording, "Demo") == "ok"
    run = await db.create_run(dev, timeout_s=60)
    await db.append_event(dev, run_id=run, agent="main", kind="user_message", data={"text": "x"})
    await db.create_timer(
        dev, run_id=run, label="t", prompt="p", due_at=datetime.now(UTC), new_chat=False
    )
    for domain in ("formlabs.com", "example.com"):
        await db.save_lead_cache(domain, contacts=[], next_offset=0, exhausted=True)

    assert await db.reset_dev_rows(["formlabs.com"], apply=True) is None  # the dev run is live
    assert await db.finish_run(run, status="done", usage={})
    expected = {
        "sessions": 1,
        "runs": 1,
        "run_history": 1,
        "timers": 1,
        "lead_cache": 1,
        "lead_lookups": 2,
    }
    assert await db.reset_dev_rows(["formlabs.com"], apply=False) == expected
    assert await db.session_exists(dev)
    assert await db.reset_dev_rows(["formlabs.com"], apply=True) == expected

    assert {s["id"] for s in await db.list_sessions()} == {recording, ran_in}
    assert await db.get_timer(timer) is not None
    assert await db.get_lead_cache("formlabs.com", max_age_days=30) is not None
    assert await db.get_lead_cache("example.com", max_age_days=30) is None
    assert await db.count_lead_lookups_since(24) == 0
