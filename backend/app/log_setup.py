"""Logging that can't leak secrets.

Every handler on the root and uvicorn loggers gets a formatter wrapper that replaces secret
values in the *formatted* output (message, args and tracebacks alike) with `[redacted]`.
uvicorn configures its loggers before it imports the app, so wrapping at import time covers them.
"""

import logging
import sys
from collections.abc import Iterable

REDACTED = "[redacted]"
_MIN_SECRET_LENGTH = 6  # shorter values would redact ordinary words
_UVICORN_LOGGERS = ("uvicorn", "uvicorn.error", "uvicorn.access")
# httpx logs every request URL (including the gateway's base URL) at INFO.
_QUIET_LOGGERS = ("httpx", "httpx2", "httpcore", "anthropic")


class RedactingFormatter(logging.Formatter):
    def __init__(self, inner: logging.Formatter | None, secrets: Iterable[str]) -> None:
        super().__init__()
        self.inner = inner or logging.Formatter("%(levelname)s %(name)s: %(message)s")
        self.secrets = sorted(
            {s for s in secrets if len(s) >= _MIN_SECRET_LENGTH}, key=len, reverse=True
        )

    def format(self, record: logging.LogRecord) -> str:
        return redact(self.inner.format(record), self.secrets)


def redact(text: str, secrets: Iterable[str]) -> str:
    for secret in secrets:
        text = text.replace(secret, REDACTED)
    return text


def install_redaction(secrets: Iterable[str]) -> None:
    secret_list = list(secrets)
    root = logging.getLogger()
    if not root.handlers:
        handler: logging.Handler = logging.StreamHandler(sys.stderr)
        handler.setFormatter(logging.Formatter("%(levelname)s %(name)s: %(message)s"))
        root.addHandler(handler)
    if root.level == logging.NOTSET or root.level > logging.INFO:
        root.setLevel(logging.INFO)
    for name in _QUIET_LOGGERS:
        logging.getLogger(name).setLevel(logging.WARNING)
    for logger in (root, *(logging.getLogger(n) for n in _UVICORN_LOGGERS)):
        for handler in logger.handlers:
            current = handler.formatter
            if isinstance(current, RedactingFormatter):
                current = current.inner
            handler.setFormatter(RedactingFormatter(current, secret_list))
