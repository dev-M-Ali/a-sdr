"""Secret scan (M0-T7). Run before every push (no CI in M0, D-029).

Run from backend/:  uv run python scripts/secret_scan.py

Searches every tracked file and the full git history for:
- key-shaped strings (`sk-…`, AWS access key ids, private-key blocks);
- the real secret values from the environment / `.env.local` (LiteLLM key and base URL, database
  URLs, their passwords and hosts), read by name.
Prints only where something was found (file, or commit and file), never the value.
Exit code 1 if anything is found.
"""

import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # make `app` importable

from app.config import REPO_ROOT, get_settings

KEY_PATTERNS = {
    "sk- key": re.compile(r"\bsk-[A-Za-z0-9_-]{20,}"),
    "AWS access key id": re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    "private key block": re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
}
MAX_FILE_BYTES = 2_000_000


def _git(*args: str) -> str:
    result = subprocess.run(  # noqa: S603
        ["git", *args],  # noqa: S607
        cwd=REPO_ROOT,
        capture_output=True,
        check=True,
        encoding="utf-8",
        errors="replace",
    )
    return result.stdout


def _findings(text: str, secrets: list[str]) -> list[str]:
    found = [name for name, pattern in KEY_PATTERNS.items() if pattern.search(text)]
    if any(secret in text for secret in secrets):
        found.append("a real secret value")
    return found


def scan_tracked_files(secrets: list[str]) -> list[str]:
    hits = []
    for name in _git("ls-files", "-z").split("\0"):
        path = REPO_ROOT / name
        if not name or not path.is_file() or path.stat().st_size > MAX_FILE_BYTES:
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        for finding in _findings(text, secrets):
            hits.append(f"{name}: {finding}")
    return hits


def scan_history(secrets: list[str]) -> list[str]:
    hits: set[str] = set()
    commit = file = "?"
    for line in _git("log", "-p", "--all", "--no-color", "--format=commit %H").splitlines():
        if line.startswith("commit "):
            commit = line.removeprefix("commit ")[:12]
        elif line.startswith("+++ b/"):
            file = line.removeprefix("+++ b/")
        elif line.startswith(("+", "-")) and not line.startswith(("+++", "---")):
            for finding in _findings(line, secrets):
                hits.add(f"commit {commit}, {file}: {finding}")
    return sorted(hits)


def main() -> int:
    secrets = [s for s in get_settings().secret_values() if len(s) >= 6]
    if not secrets:
        print("Note: no secret values set, so only key patterns are checked.")
    hits = scan_tracked_files(secrets) + scan_history(secrets)
    if hits:
        print("Possible secrets found:")
        for hit in hits:
            print(f"  {hit}")
        return 1
    print(f"Secret scan clean: tracked files and full history ({len(secrets)} values checked).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
