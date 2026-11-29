"""Clears development rows from the live database before judging (M9, D-057). No LLM calls.

From backend/, against the database in `DATABASE_URL` (read by name, never printed):
    uv run python scripts/reset_db.py            # dry run: prints what would be deleted
    uv run python scripts/reset_db.py --apply    # deletes it

Keeps the recorded chats (and any chat their timers ran in) and the starter domains' Hunter
cache; deletes every other chat with its runs, events and timers, the rest of the lead cache and
every Hunter lookup (which resets the daily Hunter cap). Refuses while a run is live.
"""

import argparse
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # make `app` importable

from app.config import get_settings
from app.db import Database

STARTER_DOMAINS = ["formlabs.com", "gymshark.com"]  # frontend/src/App.tsx, STARTERS


async def run(apply: bool) -> int:
    url = get_settings().database_url
    db = Database(url.get_secret_value() if url else None)
    if not db.configured:
        print("DATABASE_URL is not set.")
        return 1
    lost = await db.reset_dev_rows(STARTER_DOMAINS, apply=apply)
    if lost is None:
        print("A run is still running; try again once it has finished.")
        return 1
    print("Deleted:" if apply else "Would delete (dry run; pass --apply to delete):")
    for table, count in lost.items():
        print(f"  {table}: {count}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true", help="delete (default: dry run)")
    return asyncio.run(run(parser.parse_args().apply))


if __name__ == "__main__":
    sys.exit(main())
