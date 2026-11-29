"""Smoke test against a running deployment (M0-T8). No LLM calls, no spend.

Live, from backend/:
    uv run python scripts/smoke.py \
        --frontend https://<app>.vercel.app --backend https://<api>.onrender.com
    (expects origin/main's code; pass --expect-commit <sha> to override)
Local (vite preview on 4173 + uvicorn on 8000):
    uv run python scripts/smoke.py --local \
        --frontend http://localhost:4173 --backend http://localhost:8000

Checks: /health answers (waiting up to 90 s for a cold start) with the expected code, a ready
database and a configured LLM; the page loads and its bundle targets that backend, carries the
expected commit and holds no secrets; CORS allows only the frontend; API docs are off; the
recorded run (M6, D-057) replays and refuses new messages (skipped while none exists, unless
--expect-recorded).
Prints PASS/FAIL/SKIP per check, never a secret value.
"""

import argparse
import json
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urljoin, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # make `app` importable

from app.config import KEY_PATTERNS, REPO_ROOT, get_settings

FOREIGN_ORIGIN = "https://smoke-test.example"


def fetch(
    url: str, *, headers: dict[str, str] | None = None, timeout: float = 15
) -> tuple[int, dict[str, str], str]:
    request = urllib.request.Request(url, headers=headers or {})  # noqa: S310
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310
            body = response.read().decode("utf-8", errors="replace")
            return response.status, {k.lower(): v for k, v in response.headers.items()}, body
    except urllib.error.HTTPError as exc:
        return exc.code, {k.lower(): v for k, v in exc.headers.items()}, ""


def post_json(url: str, payload: dict[str, str], timeout: float = 15) -> tuple[int, str]:
    data = json.dumps(payload).encode()
    request = urllib.request.Request(  # noqa: S310
        url, data=data, headers={"Content-Type": "application/json"}, method="POST"
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310
            return response.status, response.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        return exc.code, ""


def _git(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603
        ["git", *args],  # noqa: S607
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )


def origin_main_commit() -> str:
    _git("fetch", "--quiet", "origin")
    return _git("rev-parse", "origin/main").stdout.strip()


def same_backend_code(deployed: str, expected: str) -> bool:
    """Render redeploys only when backend/ changes (rootDir), so its commit can lag behind
    main. It's current when nothing under backend/ changed between the two commits."""
    if deployed == expected:
        return True
    return _git("diff", "--quiet", deployed, expected, "--", "backend/").returncode == 0


class Report:
    def __init__(self) -> None:
        self.failed = 0

    def check(self, name: str, ok: bool, detail: str = "") -> None:
        print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f"  ({detail})" if detail else ""))
        self.failed += not ok

    @staticmethod
    def skip(name: str, reason: str) -> None:
        print(f"SKIP  {name}  ({reason})")


def replays_a_finished_run(url: str, timeout: float = 45) -> bool:
    """Reads a chat's event stream until a `run_finished` event; the stream never closes."""
    deadline = time.monotonic() + timeout
    try:
        with urllib.request.urlopen(url, timeout=15) as response:  # noqa: S310
            while time.monotonic() < deadline:
                line = response.readline()
                if not line:
                    return False
                if line.startswith(b"data:") and json.loads(line[5:]).get("type") == "run_finished":
                    return True
    except urllib.error.URLError, TimeoutError, ConnectionError, ValueError:
        pass
    return False


def get_health(backend: str) -> dict[str, str] | None:
    try:
        status, _, body = fetch(f"{backend}/health", timeout=10)
        if status == 200:
            data: dict[str, str] = json.loads(body)
            return data
    except urllib.error.URLError, TimeoutError, ConnectionError, json.JSONDecodeError:
        pass
    return None


def wait_for_health(backend: str) -> tuple[dict[str, str] | None, float]:
    """Waits out a cold start (up to 90 s), then up to 30 s more for start-up migrations."""
    started = time.monotonic()
    health = get_health(backend)
    while health is None and time.monotonic() - started < 90:
        time.sleep(5)
        health = get_health(backend)
    ready_by = time.monotonic() + 30
    while health is not None and health.get("db") == "pending" and time.monotonic() < ready_by:
        time.sleep(3)
        health = get_health(backend) or health
    return health, time.monotonic() - started


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--frontend", required=True)
    parser.add_argument("--backend", required=True)
    parser.add_argument("--expect-commit", help="defaults to origin/main (or 'dev' with --local)")
    parser.add_argument("--local", action="store_true", help="local servers: dev build, docs on")
    parser.add_argument(
        "--expect-recorded", action="store_true", help="fail if no recorded run exists (M6-T5+)"
    )
    args = parser.parse_args()
    frontend, backend = args.frontend.rstrip("/"), args.backend.rstrip("/")
    expected = args.expect_commit or ("dev" if args.local else origin_main_commit())
    frontend_origin = "{0.scheme}://{0.netloc}".format(urlsplit(frontend))
    secrets = get_settings().secret_values()
    report = Report()

    # 1. Backend health (first, so a cold start wakes while the rest runs).
    health, waited = wait_for_health(backend)
    report.check("backend /health answers 200", health is not None, f"after {waited:.0f}s")
    health = health or {}
    deployed = health.get("commit", "")
    report.check(
        "backend runs the expected code",
        bool(deployed) and same_backend_code(deployed, expected),
        f"deployed {deployed[:12]}, expected {expected[:12]}",
    )
    report.check("backend database is ready", health.get("db") == "ready", health.get("db", "?"))
    report.check("backend LLM is configured", health.get("llm") == "configured")
    # Live, research (the starter cards) needs search; a local server may run without it.
    report.check(
        "backend web search is configured",
        health.get("search") == "configured" or (args.local and health.get("search") == "missing"),
        health.get("search", "?"),
    )
    # The Lead Finder (M3) needs the Hunter key live; a local server may run without it.
    report.check(
        "backend lead search is configured",
        health.get("leads") == "configured" or (args.local and health.get("leads") == "missing"),
        health.get("leads", "?"),
    )

    # 1b. Chat API, without starting a run (no spend).
    status, _, body = fetch(f"{backend}/api/chats")
    chats = json.loads(body) if status == 200 else None
    report.check("chat list answers 200 JSON", isinstance(chats, list), f"HTTP {status}")
    status, _ = post_json(
        f"{backend}/api/chats", {"text": "x" * 1001, "visitor_id": "smoke-test-visitor"}
    )
    _, _, after = fetch(f"{backend}/api/chats")
    report.check(
        "an oversized message is refused and writes nothing",
        status == 413 and chats is not None and len(json.loads(after or "[]")) == len(chats),
        f"HTTP {status}",
    )

    status, _, body = fetch(f"{backend}/api/outbox")
    report.check(
        "outbox answers 200 JSON",
        status == 200 and isinstance(json.loads(body or "null"), list),
        f"HTTP {status}",
    )

    status, _, body = fetch(f"{backend}/api/timers")
    report.check(
        "timers answer 200 JSON",
        status == 200 and isinstance(json.loads(body or "null"), list),
        f"HTTP {status}",
    )

    # 1c. The recorded run (D-057): it replays, and a message to it is refused before any limit.
    recorded = next((c for c in chats or [] if c.get("recorded")), None)
    if recorded is None and not args.expect_recorded:
        report.skip("recorded run replays", "no recorded run yet")
    else:
        report.check("a recorded run is listed", recorded is not None)
        if recorded is not None:
            chat_url = f"{backend}/api/chats/{recorded['id']}"
            report.check("recorded run replays", replays_a_finished_run(f"{chat_url}/events"))
            status, _ = post_json(
                f"{chat_url}/messages", {"text": "smoke", "visitor_id": "smoke-test-visitor"}
            )
            report.check("recorded run refuses new messages", status == 409, f"HTTP {status}")

    # 2. Frontend page and bundle.
    status, _, html = fetch(frontend)
    report.check("frontend page loads", status == 200 and "<title>A-SDR" in html, f"HTTP {status}")
    scripts = re.findall(r'<script[^>]+src="([^"]+\.js)"', html)
    bundle = "".join(fetch(urljoin(frontend + "/", src))[2] for src in scripts)
    report.check("frontend JS bundle found", bool(bundle), f"{len(scripts)} script(s)")
    report.check("bundle targets this backend", backend in bundle)
    if expected == "dev":
        report.skip("frontend bundle carries the expected commit", "dev build")
    else:
        report.check("frontend bundle carries the expected commit", expected in bundle)
    found = [name for name, pattern in KEY_PATTERNS.items() if pattern.search(bundle)]
    report.check("bundle has no key-shaped strings", not found, ", ".join(found))
    if secrets:
        report.check(
            "bundle has no gateway URL or database credentials",
            not any(secret in bundle for secret in secrets),
            f"{len(secrets)} values checked",
        )
    else:
        report.skip("bundle has no gateway URL or database credentials", "no secrets set locally")

    # 3. CORS: the frontend's origin only.
    _, headers, _ = fetch(f"{backend}/health", headers={"Origin": frontend_origin})
    report.check(
        "CORS allows the frontend origin",
        headers.get("access-control-allow-origin") == frontend_origin,
    )
    _, headers, _ = fetch(f"{backend}/health", headers={"Origin": FOREIGN_ORIGIN})
    report.check("CORS rejects a foreign origin", "access-control-allow-origin" not in headers)

    # 4. API docs are off in production.
    if args.local:
        report.skip("API docs are off", "local development build")
    else:
        status, _, _ = fetch(f"{backend}/docs")
        report.check("API docs are off", status == 404, f"HTTP {status}")

    print(f"\n{'All checks passed.' if not report.failed else f'{report.failed} check(s) failed.'}")
    return 1 if report.failed else 0


if __name__ == "__main__":
    sys.exit(main())
