"""Timers (M5, D-054): time zones, due times and the timer caps.

The browser sends its IANA time zone; code does every conversion, so the model never computes
UTC. Due times are stored and compared in UTC; the UI shows the browser's local time.
"""

import logging
from datetime import UTC, datetime, timedelta
from typing import Final
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

logger = logging.getLogger("app.timers")

MIN_DELAY: Final = timedelta(minutes=1)
MAX_DELAY: Final = timedelta(days=14)
EXPIRY_HOURS: Final = 24  # a timer left unrun this long past due expires
TIMERS_PER_RUN: Final = 3
# Timers due within this long skip the global cap: they expire within a day anyway, so the run
# limits bound them, and the starter card's 2-minute follow-up can never be refused.
UNCAPPED_WITHIN: Final = timedelta(hours=1)
MAX_IN_MINUTES: Final = int(MAX_DELAY.total_seconds() // 60)
MAX_PROMPT_CHARS: Final = 500
MAX_LABEL_CHARS: Final = 60
TZ_MAX_CHARS: Final = 64


def resolve_tz(name: str | None) -> ZoneInfo:
    """The browser's time zone; a missing or unknown name falls back to UTC (logged)."""
    if name:
        try:
            return ZoneInfo(name)
        except ZoneInfoNotFoundError, ValueError:
            logger.warning("Unknown time zone %r; using UTC", name[:TZ_MAX_CHARS])
    else:
        logger.info("No time zone sent; using UTC")
    return ZoneInfo("UTC")


def _offset(moment: datetime) -> str:
    delta = moment.utcoffset() or timedelta(0)
    minutes = int(delta.total_seconds() // 60)
    sign = "+" if minutes >= 0 else "-"
    hours, mins = divmod(abs(minutes), 60)
    return f"UTC{sign}{hours:02d}:{mins:02d}"


def local_text(moment: datetime, tz: ZoneInfo) -> str:
    """A due time as the user reads it: "Tue 1 Dec 2026, 09:00 (Asia/Karachi, UTC+05:00)"."""
    local = moment.astimezone(tz)
    return f"{local:%a} {local.day} {local:%b %Y, %H:%M} ({tz.key}, {_offset(local)})"


def now_line(tz: ZoneInfo, now: datetime | None = None) -> str:
    """The first line of the model's user turn, so it can resolve "tomorrow at 9am"."""
    return f"<now>{local_text(now or datetime.now(UTC), tz)}</now>"


def due_time(
    *,
    in_minutes: int | None,
    at_local: str | None,
    tz: ZoneInfo,
    now: datetime | None = None,
) -> datetime | str:
    """The due time in UTC, or a message telling the model what to fix."""
    now = now or datetime.now(UTC)
    if (in_minutes is None) == (at_local is None):
        return "Give exactly one of in_minutes or at_local."
    if in_minutes is not None:
        # Checked before building a timedelta, so an absurd value can't overflow.
        if in_minutes < 1:
            return "That time is in the past or less than a minute away; pick a later time."
        if in_minutes > MAX_IN_MINUTES:
            return "Timers can be at most 14 days ahead; pick an earlier time."
        due = now + timedelta(minutes=in_minutes)
    else:
        assert at_local is not None
        try:
            naive = datetime.strptime(at_local.strip(), "%Y-%m-%dT%H:%M")
            due = naive.replace(tzinfo=tz).astimezone(UTC)
        except ValueError, OverflowError:
            return "at_local must be a local time written as YYYY-MM-DDTHH:MM."
    if due - now < MIN_DELAY - timedelta(seconds=1):
        return "That time is in the past or less than a minute away; pick a later time."
    if due - now > MAX_DELAY:
        return "Timers can be at most 14 days ahead; pick an earlier time."
    return due
