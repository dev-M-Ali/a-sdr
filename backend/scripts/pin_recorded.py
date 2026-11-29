"""Pins a chat as the recorded demo run, or unpins it (M6, D-057). No LLM calls, no spend.

From backend/, against the database in `DATABASE_URL` (read by name, never printed):
    uv run python scripts/pin_recorded.py --chat <uuid> --label "Gymshark: research to follow-up"
    uv run python scripts/pin_recorded.py --unpin <uuid>

A recorded chat is listed first under its label and refuses new messages. Pinning refuses a chat
that is still changing (a running run or a pending timer).
"""

import argparse
import asyncio
import sys
from pathlib import Path
from uuid import UUID

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # make `app` importable

from app.config import get_settings
from app.db import Database

LABEL_CHARS = 60


async def run(chat: UUID, label: str | None) -> int:
    url = get_settings().database_url
    db = Database(url.get_secret_value() if url else None)
    if not db.configured:
        print("DATABASE_URL is not set.")
        return 1
    outcome = await db.set_recorded(chat, label)
    messages = {
        "ok": f"Pinned {chat} as {label!r}." if label else f"Unpinned {chat}.",
        "not_found": f"No chat {chat}.",
        "busy": f"Chat {chat} has a running run or a pending timer; pin it once it's finished.",
    }
    print(messages[outcome])
    return 0 if outcome == "ok" else 1


def main() -> int:
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--chat", type=UUID, help="the chat to pin (needs --label)")
    group.add_argument("--unpin", type=UUID, help="the chat to unpin")
    parser.add_argument("--label", help=f"shown in the chat list, at most {LABEL_CHARS} characters")
    args = parser.parse_args()
    if args.chat is not None:
        label = (args.label or "").strip()
        if not label or len(label) > LABEL_CHARS:
            parser.error(f"--chat needs a --label of 1 to {LABEL_CHARS} characters")
        return asyncio.run(run(args.chat, label))
    return asyncio.run(run(args.unpin, None))


if __name__ == "__main__":
    sys.exit(main())
