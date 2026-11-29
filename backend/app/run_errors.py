"""Error kinds a visitor can see, each with its friendly message (docs/agents/main-agent.md).

Raw provider errors never reach the browser (engineering.md, Security): only these texts do.
"""

from typing import Final, Literal

ErrorKind = Literal[
    "visitor_limit",
    "ip_limit",
    "daily_limit",
    "budget_floor",
    "budget",
    "search_unavailable",
    "busy",
    "rate_limit",
    "unavailable",
    "interrupted",
    "timeout",
    "max_tokens",
    "refusal",
    "chat_busy",
    "input_too_long",
    "not_configured",
    "not_found",
    "recorded_chat",
    "timer_ran",
    "timer_not_found",
    "other",
]

_BUSY = "A-SDR is busy with other visitors' runs. Try again in a minute."
_BUDGET = "The demo's AI budget is used up, so live runs are paused."

MESSAGES: Final[dict[ErrorKind, str]] = {
    "visitor_limit": "You've used your {n} live runs for today. Please try again tomorrow.",
    "ip_limit": "This network has used its {n} live runs for today. Please try again tomorrow.",
    "daily_limit": "Today's live demo runs are used up. Please try again later.",
    "budget_floor": _BUDGET,
    "budget": _BUDGET,
    "search_unavailable": (
        "Web search is unavailable right now, so I can't research companies. "
        "Please try again later."
    ),
    "busy": _BUSY,
    "rate_limit": _BUSY,
    # Both the gateway and the database: the visitor can only retry either way.
    "unavailable": "A-SDR's services didn't respond. Please try again in a moment.",
    "interrupted": "This run was interrupted when the server restarted. Send it again.",
    "timeout": "This run took too long and was stopped. Try a narrower request.",
    "max_tokens": "The answer ran too long and was cut off. Try a narrower request.",
    "refusal": "The model declined this request. Try rephrasing it.",
    "chat_busy": "This chat is still working on your last message.",
    "input_too_long": "Please keep your message under {n} characters.",
    "not_configured": "Live runs aren't available right now.",
    "not_found": "This chat doesn't exist. Start a new chat instead.",
    "recorded_chat": (
        "This is a recorded demo run, so it can't continue. Start a new chat to try it live."
    ),
    "timer_ran": "This timer has already run. Open its chat to see the result.",
    "timer_not_found": "This timer has expired or no longer exists.",
    "other": "Something went wrong during this run. Please try again.",
}


def friendly(kind: ErrorKind, *, n: int | None = None) -> str:
    message = MESSAGES[kind]
    return message.format(n=n) if n is not None else message
