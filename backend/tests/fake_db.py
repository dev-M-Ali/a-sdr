"""An in-memory stand-in for `app.db.Database`, for run-engine and API tests (no Postgres).

It mirrors the real helpers' contracts, which test_db.py checks against a real database.
"""

import asyncio
import time
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta
from typing import Any, cast
from uuid import UUID, uuid4

from app.db import STALE_MARGIN_S, TIMER_EXPIRY_H, Database


class FakeDatabase:
    configured = True

    def __init__(self) -> None:
        self.sessions: dict[UUID, str] = {}
        self.recorded: dict[UUID, str] = {}  # chat id → recorded label (D-057)
        self.runs: dict[UUID, dict[str, Any]] = {}
        self.events: list[dict[str, Any]] = []
        self.read_gate: asyncio.Event | None = None  # delays read_events *after* its snapshot
        self.before_read: Callable[[], Awaitable[object]] | None = None  # runs once, first
        self.lead_cache: dict[str, dict[str, Any]] = {}
        self.lead_lookups: list[float] = []
        self.timers: dict[UUID, dict[str, Any]] = {}

    def as_db(self) -> Database:
        return cast(Database, self)

    async def create_session(self, title: str) -> UUID:
        session_id = uuid4()
        self.sessions[session_id] = title
        return session_id

    async def session_exists(self, session_id: UUID) -> bool:
        return session_id in self.sessions

    async def list_sessions(self, limit: int = 50) -> list[dict[str, Any]]:
        rows = [
            {"id": k, "title": v, "created_at": None, "recorded_label": self.recorded.get(k)}
            for k, v in self.sessions.items()
        ]
        pinned = [r for r in rows if r["recorded_label"] is not None]
        return pinned + [r for r in rows if r["recorded_label"] is None][::-1][:limit]

    async def session_recorded(self, session_id: UUID) -> bool | None:
        return None if session_id not in self.sessions else session_id in self.recorded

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

    async def get_lead_cache(self, domain: str, *, max_age_days: int) -> dict[str, Any] | None:
        row = self.lead_cache.get(domain)
        if row is None or row["fetched_at"] < time.time() - max_age_days * 86400:
            return None
        return {k: row[k] for k in ("contacts", "next_offset", "exhausted")}

    async def save_lead_cache(
        self, domain: str, *, contacts: list[dict[str, Any]], next_offset: int, exhausted: bool
    ) -> None:
        self.lead_cache[domain] = {
            "contacts": list(contacts),
            "next_offset": next_offset,
            "exhausted": exhausted,
            "fetched_at": time.time(),
        }
        self.lead_lookups.append(time.time())

    async def count_lead_lookups_since(self, hours: float) -> int:
        return sum(1 for at in self.lead_lookups if at > time.time() - hours * 3600)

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
            and e["kind"]
            in ("user_message", "message", "brief", "leads", "email", "competitors", "timer")
        ]

    # --- timers (M5) ---

    @staticmethod
    def _live(timer: dict[str, Any], now: datetime) -> bool:
        live: bool = timer["status"] == "pending" and timer["due_at"] > now - timedelta(
            hours=TIMER_EXPIRY_H
        )
        return live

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
        timer_id = uuid4()
        self.timers[timer_id] = {
            "id": timer_id,
            "session_id": session_id,
            "run_id": run_id,
            "label": label,
            "prompt": prompt,
            "due_at": due_at,
            "new_chat": new_chat,
            "status": "pending",
            "ran_at": None,
            "ran_session_id": None,
            "created_at": datetime.now(UTC),
        }
        return timer_id

    async def count_live_timers(self, *, due_after: datetime | None = None) -> int:
        now = datetime.now(UTC)
        return sum(
            1
            for t in self.timers.values()
            if self._live(t, now) and (due_after is None or t["due_at"] > due_after)
        )

    async def list_timers(
        self, *, due: int = 20, upcoming: int = 50, ran: int = 10
    ) -> list[dict[str, Any]]:
        now = datetime.now(UTC)
        timers = list(self.timers.values())
        due_now = sorted(
            (t for t in timers if self._live(t, now) and t["due_at"] <= now),
            key=lambda t: t["due_at"],
        )[:due]
        later = sorted(
            (t for t in timers if t["status"] == "pending" and t["due_at"] > now),
            key=lambda t: t["due_at"],
        )[:upcoming]
        done = sorted(
            (
                t
                for t in timers
                if t["status"] == "ran" and t["ran_at"] > now - timedelta(hours=TIMER_EXPIRY_H)
            ),
            key=lambda t: t["ran_at"],
            reverse=True,
        )[:ran]
        return [
            {**t, "chat_title": self.sessions.get(t["session_id"], "")}
            for t in due_now + later + done
        ]

    async def get_timer(self, timer_id: UUID) -> dict[str, Any] | None:
        timer = self.timers.get(timer_id)
        if timer is None:
            return None
        expired = timer["status"] == "pending" and not self._live(timer, datetime.now(UTC))
        return {**timer, "expired": expired}

    async def claim_timer(self, timer_id: UUID, ran_session_id: UUID) -> bool:
        timer = self.timers.get(timer_id)
        if timer is None or not self._live(timer, datetime.now(UTC)):
            return False
        timer.update(status="ran", ran_at=datetime.now(UTC), ran_session_id=ran_session_id)
        return True

    async def release_timer(self, timer_id: UUID, ran_session_id: UUID) -> None:
        timer = self.timers.get(timer_id)
        if timer and timer["status"] == "ran" and timer["ran_session_id"] == ran_session_id:
            timer.update(status="pending", ran_at=None, ran_session_id=None)
