"""Visitor limits and the budget floor (D-040, D-045; docs/agents/main-agent.md, "Guardrails").

Checked in this order before a run starts: per browser, per IP, runs at once, runs per day,
budget floor. Each limit set to 0 is off. The browser and IP counts live in memory (a restart
resets them, which is acceptable); IPs are hashed with a per-process salt and never stored.
"""

import asyncio
import hashlib
import logging
import secrets
import time
from collections import deque
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Final

from starlette.requests import Request

from app.config import Settings
from app.db import Database
from app.run_errors import ErrorKind

logger = logging.getLogger("app.limits")

DAY_S: Final = 24 * 3600.0
BUDGET_CACHE_S: Final = 300.0
PRUNE_EVERY_S: Final = 3600.0
# Headers that may carry the visitor's address, most trusted first. Render sits behind
# Cloudflare, which overwrites CF-Connecting-IP and True-Client-IP. The fallback is the rightmost
# X-Forwarded-For entry, which the nearest proxy appends; the leftmost one is whatever the client
# sent, so it is never used (D-045, checked live in M1-T7).
_IP_HEADERS: Final = ("cf-connecting-ip", "true-client-ip")


def client_ip(request: Request) -> tuple[str, str]:
    """The visitor's address and the header it came from."""
    for name in _IP_HEADERS:
        value = request.headers.get(name, "").strip()
        if value:
            return value, name
    last = request.headers.get("x-forwarded-for", "").split(",")[-1].strip()
    if last:
        return last, "x-forwarded-for (rightmost)"
    return (request.client.host if request.client else "unknown"), "peer"


@dataclass(frozen=True)
class Refusal:
    kind: ErrorKind
    status: int = 429
    n: int | None = None


class Limits:
    def __init__(
        self,
        settings: Settings,
        db: Database,
        *,
        runs_here: Callable[[], int],
        budget_left: Callable[[], Awaitable[float | None]],
    ) -> None:
        self._settings = settings
        self._db = db
        self._runs_here = runs_here
        self._budget_left = budget_left
        self._salt = secrets.token_bytes(16)
        self._by_visitor: dict[str, deque[float]] = {}
        self._by_ip: dict[str, deque[float]] = {}
        self._budget: tuple[float, float | None] | None = None  # (fetched at, value)
        self._pruned_at = time.monotonic()
        # Held from the limit check until the run is counted (api._admit).
        self.admission = asyncio.Lock()

    def _ip_key(self, ip: str) -> str:
        return hashlib.sha256(self._salt + ip.encode()).hexdigest()[:32]

    def log_source(self, ip: str, source: str) -> None:
        """Logs where the address came from and its salted key, never the address: two requests
        with different forged headers must share a key (the M1-T7 check)."""
        logger.info("Run request: client key %s via %s", self._ip_key(ip)[:8], source)

    @staticmethod
    def _count(window: dict[str, deque[float]], key: str, now: float) -> int:
        stamps = window.get(key)
        if stamps is None:
            return 0
        while stamps and stamps[0] <= now - DAY_S:
            stamps.popleft()
        return len(stamps)

    def _prune(self, now: float) -> None:
        if now - self._pruned_at < PRUNE_EVERY_S:
            return
        self._pruned_at = now
        for window in (self._by_visitor, self._by_ip):
            for key in [k for k, v in window.items() if not v or v[-1] <= now - DAY_S]:
                del window[key]

    async def _budget_value(self, now: float) -> float | None:
        if self._budget is None or now - self._budget[0] >= BUDGET_CACHE_S:
            value = await self._budget_left()
            if value is None:
                logger.warning("Couldn't read the remaining LLM budget; allowing runs")
            self._budget = (now, value)
        return self._budget[1]

    async def check(self, visitor_id: str, ip: str) -> Refusal | None:
        s = self._settings
        now = time.monotonic()
        self._prune(now)
        if s.runs_per_visitor_per_day and (
            self._count(self._by_visitor, visitor_id, now) >= s.runs_per_visitor_per_day
        ):
            return Refusal("visitor_limit", n=s.runs_per_visitor_per_day)
        if s.runs_per_ip_per_day and (
            self._count(self._by_ip, self._ip_key(ip), now) >= s.runs_per_ip_per_day
        ):
            return Refusal("ip_limit", n=s.runs_per_ip_per_day)
        if self._runs_here() >= s.max_concurrent_runs:
            return Refusal("busy", status=503)
        if s.runs_per_day and await self._db.count_runs_since(hours=24) >= s.runs_per_day:
            return Refusal("daily_limit")
        if s.budget_floor_usd:
            left = await self._budget_value(now)
            if left is not None and left < s.budget_floor_usd:
                return Refusal("budget_floor", status=503)
        return None

    def record(self, visitor_id: str, ip: str) -> None:
        now = time.monotonic()
        self._by_visitor.setdefault(visitor_id, deque()).append(now)
        self._by_ip.setdefault(self._ip_key(ip), deque()).append(now)
