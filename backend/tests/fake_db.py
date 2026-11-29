"""An in-memory stand-in for `app.db.Database`, for run-engine and API tests (no Postgres).

It mirrors the real helpers' contracts, which test_db.py checks against a real database.
"""

import asyncio
import time
from collections.abc import Awaitable, Callable
from typing import Any, cast
from uuid import UUID, uuid4

from app.db import STALE_MARGIN_S, Database


class FakeDatabase:
    def __init__(self) -> None:
        self.sessions: dict[UUID, str] = {}
        self.runs: dict[UUID, dict[str, Any]] = {}
        self.events: list[dict[str, Any]] = []
        self.read_gate: asyncio.Event | None = None  # delays read_events *after* its snapshot
        self.before_read: Callable[[], Awaitable[object]] | None = None  # runs once, first

    def as_db(self) -> Database:
        return cast(Database, self)

    async def create_session(self, title: str) -> UUID:
        session_id = uuid4()
        self.sessions[session_id] = title
        return session_id

    async def session_exists(self, session_id: UUID) -> bool:
        return session_id in self.sessions

    async def list_sessions(self, limit: int = 50) -> list[dict[str, Any]]:
        return [{"id": k, "title": v, "created_at": None} for k, v in self.sessions.items()][::-1][
            :limit
        ]

    async def list_emails(self, limit: int = 50) -> list[dict[str, Any]]:
        rows = [
            {
                "id": e["id"],
                "session_id": e["session_id"],
                "data": e["data"],
                "created_at": e.get("created_at"),
            }
            for e in self.events
            if e["kind"] == "email"
        ]
        return rows[::-1][:limit]

    async def append_event(
        self,
        session_id: UUID,
        *,
        agent: str,
        kind: str,
        data: dict[str, Any],
        run_id: UUID | None = None,
    ) -> int:
        event_id = len(self.events) + 1
        self.events.append(
            {
                "id": event_id,
                "session_id": session_id,
                "run_id": run_id,
                "agent": agent,
                "kind": kind,
                "data": data,
                "created_at": time.time(),
            }
        )
        return event_id

    async def read_events(self, session_id: UUID, *, after_id: int = 0) -> list[dict[str, Any]]:
        if self.before_read is not None:
            hook, self.before_read = self.before_read, None
            await hook()
        snapshot = [e for e in self.events if e["session_id"] == session_id and e["id"] > after_id]
        if self.read_gate is not None:
            await self.read_gate.wait()
        return snapshot

    async def create_run(self, session_id: UUID, *, timeout_s: float) -> UUID:
        run_id = uuid4()
        self.runs[run_id] = {
            "session_id": session_id,
            "status": "running",
            "usage": {},
            "created": time.time(),
            "deadline": time.time() + timeout_s,
        }
        return run_id

    async def finish_run(self, run_id: UUID, *, status: str, usage: dict[str, Any]) -> bool:
        run = self.runs[run_id]
        if run["status"] != "running":
            return False
        run.update(status=status, usage=usage)
        return True

    async def run_status(self, run_id: UUID) -> str | None:
        run = self.runs.get(run_id)
        return None if run is None else str(run["status"])

    async def active_run(self, session_id: UUID) -> UUID | None:
        now = time.time()
        for run_id, run in reversed(self.runs.items()):
            if (
                run["session_id"] == session_id
                and run["status"] == "running"
                and now <= run["deadline"] + STALE_MARGIN_S
            ):
                return run_id
        return None

    async def expire_stale_runs(
        self, *, message: str, session_id: UUID | None = None
    ) -> list[UUID]:
        now = time.time()
        expired = []
        for run_id, run in self.runs.items():
            if (
                run["status"] == "running"
                and now > run["deadline"] + STALE_MARGIN_S
                and session_id in (None, run["session_id"])
            ):
                run["status"] = "interrupted"
                expired.append(run_id)
                await self.append_event(
                    run["session_id"],
                    run_id=run_id,
                    agent="main",
                    kind="run_finished",
                    data={"status": "interrupted", "error_kind": "interrupted", "message": message},
                )
        return expired

    async def count_runs_since(self, hours: float) -> int:
        return sum(1 for run in self.runs.values() if run["created"] > time.time() - hours * 3600)

    async def count_tool_calls_since(self, tool: str, hours: float) -> int:
        since = time.time() - hours * 3600
        return sum(
            1
            for e in self.events
            if e["kind"] == "tool_started"
            and e["data"].get("tool") == tool
            and e["created_at"] > since
        )

    async def recent_turns(self, session_id: UUID, *, turns: int) -> list[dict[str, Any]]:
        done = [
            run_id
            for run_id, run in self.runs.items()
            if run["session_id"] == session_id and run["status"] == "done"
        ][-turns:]
        return [
            {"run_id": e["run_id"], "kind": e["kind"], "data": e["data"]}
            for e in self.events
            if e["run_id"] in done
            and e["kind"] in ("user_message", "message", "brief", "email", "competitors")
        ]
