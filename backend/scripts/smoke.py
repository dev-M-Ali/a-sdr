"""Smoke test against a running deployment (M0-T8). No LLM calls, no spend.

Live, from backend/:
    uv run python scripts/smoke.py --frontend https://<app>.vercel.app --backend https://<api>.onrender.com
    (expects both to run origin/main's commit; pass --expect-commit <sha> to override)
Local (vite preview on 4173 + uvicorn on 8000):
    uv run python scripts/smoke.py --local \
        --frontend http://localhost:4173 --backend http://localhost:8000

Checks: the page loads; its JS bundle has the expected commit and no secrets; /health answers
(waiting up to 90 s for a cold start) with the expected commit; CORS allows only the frontend;
API docs are off in production. Prints PASS/FAIL per check, never a secret value.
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

from app.config import REPO_ROOT, get_settings

SK_KEY = re.compile(r"\bsk-[A-Za-z0-9_-]{20,}")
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


def origin_main_commit() -> str:
    subprocess.run(["git", "fetch", "--quiet", "origin"], cwd=REPO_ROOT, check=True)  # noqa: S607
    result = subprocess.run(
        ["git", "rev-parse", "origin/main"],  # noqa: S607
        cwd=REPO_ROOT,
        capture_output=True,
        check=True,
        text=True,
    )
    return result.stdout.strip()


class Report:
    def __init__(self) -> None:
        self.failed = 0

    def check(self, name: str, ok: bool, detail: str = "") -> None:
        print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f"  ({detail})" if detail else ""))
        self.failed += not ok


def wait_for_health(backend: str) -> tuple[int, dict[str, object], float]:
    started = time.monotonic()
    while True:
        try:
            status, _, body = fetch(f"{backend}/health", timeout=10)
            if status == 200:
                data: dict[str, object] = json.loads(body)
                return status, data, time.monotonic() - started
        except urllib.error.URLError, TimeoutError, ConnectionError, json.JSONDecodeError:
            status = 0
        if time.monotonic() - started > 90:
            return status, {}, time.monotonic() - started
        time.sleep(5)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--frontend", required=True)
    parser.add_argument("--backend", required=True)
    parser.add_argument("--expect-commit", help="defaults to origin/main (or 'dev' with --local)")
    parser.add_argument("--local", action="store_true", help="local servers: dev build, docs on")
    args = parser.parse_args()
    frontend, backend = args.frontend.rstrip("/"), args.backend.rstrip("/")
    expected = args.expect_commit or ("dev" if args.local else origin_main_commit())
    frontend_origin = "{0.scheme}://{0.netloc}".format(urlsplit(frontend))
    secrets = [s for s in get_settings().secret_values() if len(s) >= 6]
    report = Report()

    # 1. Backend health (first, so a cold start wakes while the rest runs).
    status, health, waited = wait_for_health(backend)
    report.check("backend /health answers 200", status == 200, f"after {waited:.0f}s")
    report.check(
        "backend runs the expected commit",
        health.get("commit") == expected,
        f"expected {expected[:12]}, got {str(health.get('commit'))[:12]}",
    )

    # 2. Frontend page and bundle.
    status, _, html = fetch(frontend)
    report.check("frontend page loads", status == 200 and "<title>A-SDR" in html, f"HTTP {status}")
    scripts = re.findall(r'<script[^>]+src="([^"]+\.js)"', html)
    bundle = "".join(fetch(urljoin(frontend + "/", src))[2] for src in scripts)
    report.check("frontend JS bundle found", bool(bundle), f"{len(scripts)} script(s)")
    if expected == "dev":
        print("SKIP  frontend commit check (dev build)")
    else:
        report.check("frontend bundle carries the expected commit", expected in bundle)
    report.check("bundle has no sk- key", not SK_KEY.search(bundle))
    report.check(
        "bundle has no gateway URL or database credentials",
        not any(secret in bundle for secret in secrets),
        f"{len(secrets)} values checked" if secrets else "no secret values set locally",
    )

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
        print("SKIP  API docs check (local development build)")
    else:
        status, _, _ = fetch(f"{backend}/docs")
        report.check("API docs are off", status == 404, f"HTTP {status}")

    print(f"\n{'All checks passed.' if not report.failed else f'{report.failed} check(s) failed.'}")
    return 1 if report.failed else 0


if __name__ == "__main__":
    sys.exit(main())
