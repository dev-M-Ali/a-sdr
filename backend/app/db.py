"""Neon Postgres memory store (D-019, D-024).

- Sync psycopg in worker threads (D-026): async psycopg can't run on Windows' default event loop.
- One short-lived connection per operation, so no idle connection keeps Neon's compute awake
  (100 compute-hours a month on the free plan).
- Migrations run in the background at start-up, retrying, and again on first use if still pending,
  so one Neon hiccup at boot never disables the database for the rest of judging.
"""

import asyncio
import logging
from collections.abc import Awaitable, Callable
from datetime import datetime
from pathlib import Path
from typing import Any, Final
from uuid import UUID

import psycopg
from psycopg.rows import DictRow, dict_row
from psycopg.types.json import Jsonb

from app.timers import EXPIRY_HOURS

logger = logging.getLogger("app.db")

MIGRATIONS_DIR: Final = Path(__file__).resolve().parents[1] / "migrations"
CONNECT_TIMEOUT_S: Final = 10
_MIGRATION_LOCK_KEY: Final = 7_202_611  # any constant; serialises migrations across processes
# A `running` run past its deadline by more than this is dead (its server stopped).
STALE_MARGIN_S: Final = 30
# A live timer is `pending` and less than TIMER_EXPIRY_H past due; older ones have expired.
TIMER_EXPIRY_H: Final = EXPIRY_HOURS


class DatabaseUnavailableError(RuntimeError):
    """The database isn't configured or can't be reached. Messages hold no connection details."""


class MigrationError(RuntimeError):
    """A migration file failed to apply. The message is the file name."""


class Database:
    def __init__(self, url: str | None) -> None:
        self._url = url
        self._ready = False
        self._lock = asyncio.Lock()

    @property
    def configured(self) -> bool:
        return self._url is not None

    @property
    def ready(self) -> bool:
        return self._ready

    def _connect(self) -> psycopg.Connection[DictRow]:
        if self._url is None:
            raise DatabaseUnavailableError("DATABASE_URL is not set.")
        return psycopg.connect(
            self._url,
            connect_timeout=CONNECT_TIMEOUT_S,
            prepare_threshold=None,  # Neon's pooled endpoint is PgBouncer
            row_factory=dict_row,
        )

    def _migrate_sync(self) -> list[str]:
        with self._connect() as conn, conn.transaction():
            conn.execute("SELECT pg_advisory_xact_lock(%s)", (_MIGRATION_LOCK_KEY,))
            conn.execute(
                "CREATE TABLE IF NOT EXISTS schema_migrations ("
                " version text PRIMARY KEY,"
                " applied_at timestamptz NOT NULL DEFAULT now())"
            )
            done = {row["version"] for row in conn.execute("SELECT version FROM schema_migrations")}
            applied = []
            # All pending files run in this one transaction: all or nothing.
            for path in sorted(MIGRATIONS_DIR.glob("*.sql")):
                if path.stem in done:
                    continue
                try:
                    conn.execute(path.read_bytes())
                except psycopg.OperationalError:
                    raise
                except psycopg.Error as exc:
                    raise MigrationError(path.name) from exc
                conn.execute("INSERT INTO schema_migrations (version) VALUES (%s)", (path.stem,))
                applied.append(path.stem)
        return applied

    async def ensure_schema(self) -> None:
        if self._ready:
            return
        async with self._lock:
            if self._ready:
                return
            try:
                applied = await asyncio.to_thread(self._migrate_sync)
            except MigrationError as exc:
                # A bug in a migration file, not an outage: say which file.
                cause = type(exc.__cause__).__name__
                logger.error("Database migration %s failed (%s)", exc, cause)
                raise DatabaseUnavailableError(f"Database migration {exc} failed.") from exc
            except psycopg.Error as exc:
                raise DatabaseUnavailableError(
                    f"Database unreachable ({type(exc).__name__})."
                ) from exc
            self._ready = True
            logger.info("Database migrations applied: %s", ", ".join(applied) or "none pending")

    async def migrate_in_background(
        self,
        *,
        attempts: int = 6,
        first_wait: float = 2.0,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        """Start-up task. Never raises: on failure, the next database call retries."""
        wait = first_wait
        for attempt in range(1, attempts + 1):
            try:
                await self.ensure_schema()
                return
            except DatabaseUnavailableError as exc:
                logger.warning("Database not ready (attempt %s/%s): %s", attempt, attempts, exc)
            if attempt < attempts:
                await sleep(wait)
                wait = min(wait * 2, 60.0)

    async def _run[T](self, operation: Callable[[psycopg.Connection[DictRow]], T]) -> T:
        await self.ensure_schema()

        def work() -> T:
            with self._connect() as conn:
                return operation(conn)

        try:
            return await asyncio.to_thread(work)
        except psycopg.OperationalError as exc:
            raise DatabaseUnavailableError(f"Database unreachable ({type(exc).__name__}).") from exc

    async def create_session(self, title: str) -> UUID:
        def op(conn: psycopg.Connection[DictRow]) -> UUID:
            row = conn.execute(
                "INSERT INTO sessions (title) VALUES (%s) RETURNING id", (title,)
            ).fetchone()
            assert row is not None
            session_id: UUID = row["id"]
            return session_id

        return await self._run(op)

    async def list_sessions(self, limit: int = 50) -> list[dict[str, Any]]:
        """Recorded chats first (D-057), then the `limit` newest others; recorded ones never
        fall off the list."""

        def op(conn: psycopg.Connection[DictRow]) -> list[dict[str, Any]]:
            return conn.execute(
                "SELECT * FROM ("
                " (SELECT id, title, created_at, recorded_label FROM sessions"
                "  WHERE recorded_label IS NOT NULL)"
                " UNION ALL"
                " (SELECT id, title, created_at, recorded_label FROM sessions"
                "  WHERE recorded_label IS NULL ORDER BY created_at DESC LIMIT %s)"
                ") listed ORDER BY recorded_label IS NULL, created_at DESC",
                (limit,),
            ).fetchall()

        return await self._run(op)

    async def session_recorded(self, session_id: UUID) -> bool | None:
        """None when the chat doesn't exist; otherwise whether it is a recorded run (D-057)."""

        def op(conn: psycopg.Connection[DictRow]) -> bool | None:
            row = conn.execute(
                "SELECT recorded_label FROM sessions WHERE id = %s", (session_id,)
            ).fetchone()
            return None if row is None else row["recorded_label"] is not None

        return await self._run(op)

    async def set_recorded(self, session_id: UUID, label: str | None) -> str:
        """Pins (a label) or unpins (None) a chat as the recorded run, for scripts/pin_recorded.py.
        Returns "ok", "not_found" or "busy" (a running run or a pending timer: still changing)."""

        def op(conn: psycopg.Connection[DictRow]) -> str:
            with conn.transaction():
                if (
                    conn.execute(
                        "SELECT 1 FROM sessions WHERE id = %s FOR UPDATE", (session_id,)
                    ).fetchone()
                    is None
                ):
                    return "not_found"
                if (
                    label is not None
                    and conn.execute(
                        "SELECT 1 FROM runs WHERE session_id = %s AND status = 'running'"
                        " UNION ALL SELECT 1 FROM timers WHERE session_id = %s"
                        "  AND status = 'pending' AND due_at > now() - make_interval(hours => %s)",
                        (session_id, session_id, TIMER_EXPIRY_H),
                    ).fetchone()
                ):
                    return "busy"
                conn.execute(
                    "UPDATE sessions SET recorded_label = %s WHERE id = %s", (label, session_id)
                )
                return "ok"

        return await self._run(op)

    async def reset_dev_rows(
        self, keep_domains: list[str], *, apply: bool
    ) -> dict[str, int] | None:
        """Clears development rows before judging, for scripts/reset_db.py (M9, D-057): every chat
        except the recorded ones and the chats their timers ran in (each chat's runs, events and
        timers go with it), the lead cache except `keep_domains`, and every Hunter lookup.
        Returns the rows each table loses (rolled back unless `apply`); None while a run is live."""

        counts = {
            "sessions": "SELECT count(*) FROM sessions WHERE id = ANY(%(ids)s)",
            "runs": "SELECT count(*) FROM runs WHERE session_id = ANY(%(ids)s)",
            "run_history": "SELECT count(*) FROM run_history WHERE session_id = ANY(%(ids)s)",
            "timers": "SELECT count(*) FROM timers WHERE session_id = ANY(%(ids)s)",
            "lead_cache": "SELECT count(*) FROM lead_cache WHERE domain <> ALL(%(keep)s)",
            "lead_lookups": "SELECT count(*) FROM lead_lookups",
        }

        def op(conn: psycopg.Connection[DictRow]) -> dict[str, int] | None:
            with conn.transaction():
                if conn.execute(
                    "SELECT 1 FROM runs WHERE status = 'running'"
                    " AND now() <= deadline_at + make_interval(secs => %s)",
                    (STALE_MARGIN_S,),
                ).fetchone():
                    return None
                ids = [
                    row["id"]
                    for row in conn.execute(
                        "SELECT id FROM sessions WHERE recorded_label IS NULL AND id NOT IN ("
                        " SELECT t.ran_session_id FROM timers t JOIN sessions s"
                        " ON s.id = t.session_id"
                        " WHERE s.recorded_label IS NOT NULL AND t.ran_session_id IS NOT NULL)"
                    )
                ]
                params = {"ids": ids, "keep": keep_domains}
                lost = {}
                for table, sql in counts.items():
                    row = conn.execute(sql, params).fetchone()
                    assert row is not None
                    lost[table] = int(row["count"])
                if apply:
                    conn.execute("DELETE FROM sessions WHERE id = ANY(%(ids)s)", params)
                    conn.execute("DELETE FROM lead_cache WHERE domain <> ALL(%(keep)s)", params)
                    conn.execute("DELETE FROM lead_lookups")
                return lost

        return await self._run(op)

    async def list_emails(self, limit: int = 50) -> list[dict[str, Any]]:
        """The outbox (D-049): the newest saved `email` events of every chat."""

        def op(conn: psycopg.Connection[DictRow]) -> list[dict[str, Any]]:
            return conn.execute(
                "SELECT id, session_id, data, created_at FROM run_history"
                " WHERE kind = 'email' ORDER BY created_at DESC, id DESC LIMIT %s",
                (limit,),
            ).fetchall()

        return await self._run(op)

    async def session_exists(self, session_id: UUID) -> bool:
        def op(conn: psycopg.Connection[DictRow]) -> bool:
            return (
                conn.execute("SELECT 1 FROM sessions WHERE id = %s", (session_id,)).fetchone()
                is not None
            )

        return await self._run(op)

    async def append_event(
        self,
        session_id: UUID,
        *,
        agent: str,
        kind: str,
        data: dict[str, Any],
        run_id: UUID | None = None,
    ) -> int:
        """Appends one run-history row and returns its id (an artifact's reference)."""

        def op(conn: psycopg.Connection[DictRow]) -> int:
            row = conn.execute(
                "INSERT INTO run_history (session_id, run_id, agent, kind, data)"
                " VALUES (%s, %s, %s, %s, %s) RETURNING id",
                (session_id, run_id, agent, kind, Jsonb(data)),
            ).fetchone()
            assert row is not None
            event_id: int = row["id"]
            return event_id

        return await self._run(op)

    async def read_events(self, session_id: UUID, *, after_id: int = 0) -> list[dict[str, Any]]:
        def op(conn: psycopg.Connection[DictRow]) -> list[dict[str, Any]]:
            return conn.execute(
                "SELECT id, run_id, agent, kind, data, created_at FROM run_history"
                " WHERE session_id = %s AND id > %s ORDER BY id",
                (session_id, after_id),
            ).fetchall()

        return await self._run(op)

    # --- runs (M1, D-042) ---

    async def create_run(self, session_id: UUID, *, timeout_s: float) -> UUID:
        """A new `running` run. The deadline uses the database's clock, shared by every server."""

        def op(conn: psycopg.Connection[DictRow]) -> UUID:
            row = conn.execute(
                "INSERT INTO runs (session_id, deadline_at)"
                " VALUES (%s, now() + make_interval(secs => %s)) RETURNING id",
                (session_id, timeout_s),
            ).fetchone()
            assert row is not None
            run_id: UUID = row["id"]
            return run_id

        return await self._run(op)

    async def finish_run(self, run_id: UUID, *, status: str, usage: dict[str, Any]) -> bool:
        """Sets a run's final status, only if it is still `running` (another server or the
        stale-run sweep may have ended it). Returns whether this call ended it."""

        def op(conn: psycopg.Connection[DictRow]) -> bool:
            cur = conn.execute(
                "UPDATE runs SET status = %s, usage = %s, finished_at = now()"
                " WHERE id = %s AND status = 'running'",
                (status, Jsonb(usage), run_id),
            )
            return cur.rowcount == 1

        return await self._run(op)

    async def run_status(self, run_id: UUID) -> str | None:
        def op(conn: psycopg.Connection[DictRow]) -> str | None:
            row = conn.execute("SELECT status FROM runs WHERE id = %s", (run_id,)).fetchone()
            return None if row is None else str(row["status"])

        return await self._run(op)

    async def active_run(self, session_id: UUID) -> UUID | None:
        """The chat's run that is still `running` and within its deadline, if any."""

        def op(conn: psycopg.Connection[DictRow]) -> UUID | None:
            row = conn.execute(
                "SELECT id FROM runs WHERE session_id = %s AND status = 'running'"
                " AND now() <= deadline_at + make_interval(secs => %s)"
                " ORDER BY created_at DESC LIMIT 1",
                (session_id, STALE_MARGIN_S),
            ).fetchone()
            if row is None:
                return None
            run_id: UUID = row["id"]
            return run_id

        return await self._run(op)

    async def expire_stale_runs(
        self, *, message: str, session_id: UUID | None = None
    ) -> list[UUID]:
        """Marks runs past their deadline (plus a margin) `interrupted` and appends their
        `run_finished` event, in one transaction. Scoped to one chat when `session_id` is set."""

        def op(conn: psycopg.Connection[DictRow]) -> list[UUID]:
            with conn.transaction():
                rows = conn.execute(
                    "UPDATE runs SET status = 'interrupted', finished_at = now()"
                    " WHERE status = 'running'"
                    " AND now() > deadline_at + make_interval(secs => %s)"
                    " AND (%s::uuid IS NULL OR session_id = %s)"
                    " RETURNING id, session_id",
                    (STALE_MARGIN_S, session_id, session_id),
                ).fetchall()
                for row in rows:
                    conn.execute(
                        "INSERT INTO run_history (session_id, run_id, agent, kind, data)"
                        " VALUES (%s, %s, 'main', 'run_finished', %s)",
                        (
                            row["session_id"],
                            row["id"],
                            Jsonb(
                                {
                                    "status": "interrupted",
                                    "error_kind": "interrupted",
                                    "message": message,
                                }
                            ),
                        ),
                    )
            return [row["id"] for row in rows]

        return await self._run(op)

    async def count_runs_since(self, hours: float) -> int:
        def op(conn: psycopg.Connection[DictRow]) -> int:
            row = conn.execute(
                "SELECT count(*) AS n FROM runs"
                " WHERE created_at > now() - make_interval(secs => %s)",
                (hours * 3600,),
            ).fetchone()
            assert row is not None
            return int(row["n"])

        return await self._run(op)

    async def count_tool_calls_since(self, tool: str, hours: float) -> int:
        """Tool calls started in the window, from the saved `tool_started` events."""

        def op(conn: psycopg.Connection[DictRow]) -> int:
            row = conn.execute(
                "SELECT count(*) AS n FROM run_history WHERE kind = 'tool_started'"
                " AND created_at > now() - make_interval(secs => %s) AND data->>'tool' = %s",
                (hours * 3600, tool),
            ).fetchone()
            assert row is not None
            return int(row["n"])

        return await self._run(op)

    # --- timers (M5, D-054): public; a pending timer 24 h past due has expired ---

    async def create_timer(
        self,
        session_id: UUID,
        *,
        run_id: UUID | None,
        label: str,
        prompt: str,
        due_at: datetime,
        new_chat: bool,
    ) -> UUID:
        def op(conn: psycopg.Connection[DictRow]) -> UUID:
            row = conn.execute(
                "INSERT INTO timers (session_id, run_id, label, prompt, due_at, new_chat)"
                " VALUES (%s, %s, %s, %s, %s, %s) RETURNING id",
                (session_id, run_id, label, prompt, due_at, new_chat),
            ).fetchone()
            assert row is not None
            timer_id: UUID = row["id"]
            return timer_id

        return await self._run(op)

    async def count_live_timers(self, *, due_after: datetime | None = None) -> int:
        """Live timers, or only those due after `due_after` (the global cap's count)."""

        def op(conn: psycopg.Connection[DictRow]) -> int:
            row = conn.execute(
                "SELECT count(*) AS n FROM timers WHERE status = 'pending'"
                " AND due_at > now() - make_interval(hours => %s)"
                " AND (%s::timestamptz IS NULL OR due_at > %s)",
                (TIMER_EXPIRY_H, due_after, due_after),
            ).fetchone()
            assert row is not None
            return int(row["n"])

        return await self._run(op)

    async def list_timers(
        self, *, due: int = 20, upcoming: int = 50, ran: int = 10
    ) -> list[dict[str, Any]]:
        """Live timers already due (oldest first), then upcoming ones (soonest first), then those
        that ran in the last 24 h (newest first), each with its chat's title."""

        def op(conn: psycopg.Connection[DictRow]) -> list[dict[str, Any]]:
            # One statement; the group number keeps the three lists in order.
            return conn.execute(
                "SELECT * FROM ("
                " (SELECT t.*, s.title AS chat_title, 0 AS grp, t.due_at AS sort_at"
                "  FROM timers t JOIN sessions s ON s.id = t.session_id"
                "  WHERE t.status = 'pending' AND t.due_at <= now()"
                "  AND t.due_at > now() - make_interval(hours => %s)"
                "  ORDER BY t.due_at LIMIT %s)"
                " UNION ALL"
                " (SELECT t.*, s.title, 1, t.due_at FROM timers t"
                "  JOIN sessions s ON s.id = t.session_id"
                "  WHERE t.status = 'pending' AND t.due_at > now() ORDER BY t.due_at LIMIT %s)"
                " UNION ALL"
                " (SELECT t.*, s.title, 2, now() - (t.ran_at - now()) FROM timers t"
                "  JOIN sessions s ON s.id = t.session_id WHERE t.status = 'ran'"
                "  AND t.ran_at > now() - make_interval(hours => %s)"
                "  ORDER BY t.ran_at DESC LIMIT %s)"
                ") AS listed ORDER BY grp, sort_at",
                (TIMER_EXPIRY_H, due, upcoming, TIMER_EXPIRY_H, ran),
            ).fetchall()

        return await self._run(op)

    async def get_timer(self, timer_id: UUID) -> dict[str, Any] | None:
        """A timer with `expired` set, or None if it doesn't exist."""

        def op(conn: psycopg.Connection[DictRow]) -> dict[str, Any] | None:
            return conn.execute(
                "SELECT *, (status = 'pending'"
                " AND due_at <= now() - make_interval(hours => %s)) AS expired"
                " FROM timers WHERE id = %s",
                (TIMER_EXPIRY_H, timer_id),
            ).fetchone()

        return await self._run(op)

    async def claim_timer(self, timer_id: UUID, ran_session_id: UUID) -> bool:
        """Marks a live timer as ran, in one statement, so two clicks or two servers can't both
        claim it. Returns whether this call claimed it."""

        def op(conn: psycopg.Connection[DictRow]) -> bool:
            cur = conn.execute(
                "UPDATE timers SET status = 'ran', ran_at = now(), ran_session_id = %s"
                " WHERE id = %s AND status = 'pending'"
                " AND due_at > now() - make_interval(hours => %s)",
                (ran_session_id, timer_id, TIMER_EXPIRY_H),
            )
            return cur.rowcount == 1

        return await self._run(op)

    async def release_timer(self, timer_id: UUID, ran_session_id: UUID) -> None:
        """Undoes this claim when its run failed to start, so the timer can run again."""

        def op(conn: psycopg.Connection[DictRow]) -> None:
            conn.execute(
                "UPDATE timers SET status = 'pending', ran_at = NULL, ran_session_id = NULL"
                " WHERE id = %s AND status = 'ran' AND ran_session_id = %s",
                (timer_id, ran_session_id),
            )

        await self._run(op)

    # --- lead cache (M3, D-050): masked Hunter results, a cost cache, never memory ---

    async def get_lead_cache(self, domain: str, *, max_age_days: int) -> dict[str, Any] | None:
        """The domain's cached candidates, unless older than `max_age_days`."""

        def op(conn: psycopg.Connection[DictRow]) -> dict[str, Any] | None:
            return conn.execute(
                "SELECT contacts, next_offset, exhausted FROM lead_cache WHERE domain = %s"
                " AND fetched_at > now() - make_interval(days => %s)",
                (domain, max_age_days),
            ).fetchone()

        return await self._run(op)

    async def save_lead_cache(
        self, domain: str, *, contacts: list[dict[str, Any]], next_offset: int, exhausted: bool
    ) -> None:
        """Stores the domain's candidates after a fresh Hunter call, and counts that call."""

        def op(conn: psycopg.Connection[DictRow]) -> None:
            with conn.transaction():
                conn.execute(
                    "INSERT INTO lead_cache (domain, contacts, next_offset, exhausted)"
                    " VALUES (%s, %s, %s, %s) ON CONFLICT (domain) DO UPDATE SET"
                    " contacts = EXCLUDED.contacts, next_offset = EXCLUDED.next_offset,"
                    " exhausted = EXCLUDED.exhausted, fetched_at = now()",
                    (domain, Jsonb(contacts), next_offset, exhausted),
                )
                conn.execute("INSERT INTO lead_lookups (domain) VALUES (%s)", (domain,))

        await self._run(op)

    async def count_lead_lookups_since(self, hours: float) -> int:
        def op(conn: psycopg.Connection[DictRow]) -> int:
            row = conn.execute(
                "SELECT count(*) AS n FROM lead_lookups"
                " WHERE created_at > now() - make_interval(secs => %s)",
                (hours * 3600,),
            ).fetchone()
            assert row is not None
            return int(row["n"])

        return await self._run(op)

    async def recent_turns(self, session_id: UUID, *, turns: int) -> list[dict[str, Any]]:
        """The user messages, final messages, briefs, emails, leads, battlecards and timers of the
        chat's last `turns` finished (`done`) runs, oldest first: the compact history for the next
        turn."""

        def op(conn: psycopg.Connection[DictRow]) -> list[dict[str, Any]]:
            return conn.execute(
                "SELECT h.run_id, h.kind, h.data FROM run_history h"
                " WHERE h.run_id IN ("
                "   SELECT id FROM runs WHERE session_id = %s AND status = 'done'"
                "   ORDER BY created_at DESC LIMIT %s)"
                " AND h.kind IN"
                " ('user_message', 'message', 'brief', 'leads', 'email', 'competitors', 'timer')"
                " ORDER BY h.id",
                (session_id, turns),
            ).fetchall()

        return await self._run(op)
