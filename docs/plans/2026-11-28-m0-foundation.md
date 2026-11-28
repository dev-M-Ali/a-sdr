# M0 Foundation: plan

## TL;DR

**Goal:** a clean, tested, deployed skeleton that every later agent builds on: Python + Pydantic AI backend talking to the LiteLLM gateway, Neon Postgres memory store, React UI shell in the Sage theme with the backend wake-up loader, local quality gates, and a smoke-tested live URL (last step).
**Rubric criteria served:** Technical execution (clean build, tested, no secrets, deliberate models), Presentation & live product (fast themed shell, never-frozen wake-up), and the base for Completeness (LLM client and memory that M1's agents use).
**How judges will see it:** not directly. M0 ships no agent. It makes the M1 flow fast, stable and safe.

**High-level flow**
1. Create branch `M0-foundation`; save this plan in `docs/plans/`; log the decisions below.
2. Backend scaffold (FastAPI, `/health`, config, CORS, safe errors, log redaction).
3. LLM client (Pydantic AI `AnthropicModel` → gateway), tested offline, including the exact request it sends.
4. One opt-in live gateway check run (Haiku-first, well under the $2 cap); results go into the docs.
5. Neon memory store: schema migration plus small read/write helpers, tested against a local Postgres 18.
6. React shell: theme tokens, chat beside graph layout, wake-up loader.
7. Local secret scan and the smoke-test script. No CI in M0 (owner's choice, D-029); the quality gates run locally before every push.
8. Docs brought up to date (CLAUDE.md commands, repo layout, `.env.example`, short README, stale facts fixed).
9. Independent code review of the branch → fixes.
10. **Last:** merge to `main` → Render + Vercel deploy → smoke test on the live URLs → owner signs off.

## Context

Every stack decision is settled (D-015, D-017, D-018, D-019, D-021), and the owner signed off the stack (O-2). M0 turns them into working code and a deploy pipeline, so M1 can focus purely on the main agent and Lead Finder. Today there is no code: the repo holds docs only, plus `.env.local` with `LITELLM_BASE_URL` and `LITELLM_API_KEY`. The machine runs Windows, Python 3.14.0, Node 22 and a stopped local Postgres 18; `uv` and `gh` are not installed. Neon runs Postgres 18.

**Spec:** plan mode replaced `/superpowers:brainstorming` at the owner's request. The decisions table and the Details section below serve as the spec (workflow §2).

## Decisions from the owner's answers (logged in T1)

| New ID | Decision |
|---|---|
| D-022 | **M0 development LLM spend cap: $2, Haiku by default.** Sonnet only for checks that test Sonnet's own behaviour. Tests never call the LLM. |
| D-023 | **No production-freeze mechanism; one session at a time.** The owner starts every session and will start none after submission. D-006 (no pushes after submission) stands. With no parallel sessions, the roadmap is edited on the working branch. Amends workflow §6 ("roadmap only on main") and §7 ("M0 decides the mechanism"). |
| D-024 | **One Neon database for development and production** (owner's choice). Automated tests never touch it: they use a localhost-only `TEST_DATABASE_URL` (the local Postgres 18, matching Neon). While this holds, **migrations are additive only** (a branch's migration reaches the live DB before the merge). Development rows land in the live data, so M7 gets a "clean dev rows" item. |
| D-025 | **Layout adopted:** chat beside the orchestration graph (ui.md proposal → adopted). |
| D-026 | **M0 conventions:** `uv` for Python (exact pins in `uv.lock`); Python 3.14; `pydantic-ai-slim[anthropic,retries]` pinned exactly; sync `psycopg` 3 called through `asyncio.to_thread` (async psycopg doesn't run on Windows' default event loop; no ORM); npm with exact pins; ruff + mypy + pytest; ESLint + tsc + Vitest. Model names are constants in code, each with an explicit Pydantic AI profile; there is no `LITELLM_MODEL` variable. |
| D-027 | **Models: the main agent runs on Sonnet; every subagent (critics included) defaults to Haiku** and moves to Sonnet only when traces or evals show Haiku is too weak (competitor analysis is the likely first case). Amends engineering.md's "Two models" rule. |
| D-028 | **The repo goes public at M7, right before submission**, so the code and a guessable backend address aren't exposed while the app can spend budget (extends D-010). Render and Vercel deploy from the private repo until then. Live URLs stay out of the docs until M7. |
| D-029 | **No CI in M0** (owner's choice; the owner handles it manually). The quality gates (build, typecheck, lint, tests, secret scan) run locally before every push. Amends workflow §5 ("CI enforces it once M0 sets it up") and the roadmap's M0 row. |

## Owner actions (owner queue)

| When | Action |
|---|---|
| Any time (O-4) | Add the proposed allowlist (Appendix A) to `.claude/settings.json`, if you agree with it. |
| Before T5's local run (O-3) | Create the Neon project in the console (no `neonctl init`), region **AWS Singapore (ap-southeast-1)**, matching Render. Put the **pooled** connection string in `.env.local` as `DATABASE_URL`. |
| Before T5's tests | Start your local Postgres 18 server, create an empty database `asdr_test`, and put its connection string in `.env.local` as `TEST_DATABASE_URL` (the tests refuse any non-localhost host). Without it, the DB tests are skipped and T5 can't pass. |
| Before T11 (O-3) | Vercel Hobby and Render free accounts, linked to GitHub with access to the private repo. Choose the Vercel project name: it becomes the public `<name>.vercel.app`. |
| During T11 | Create the Render service from `render.yaml` (Blueprint, region Singapore) and the Vercel project; I give exact clicks. Paste the secret values into their env-var screens. |
| End of T11 | Sign off the live app (milestone end). |
| M7 (new O-22, D-028) | Make the repo public before submitting. |

**Approving this plan also approves** Claude running `py -m pip install --user uv` (a new local tool, from PyPI) at the start of T2.

## Tasks

Each task: acceptance check · depends on · touches. Built in order, in this session. Subagents may build T5 and T6 in parallel (their files don't overlap). Subagents don't commit or edit the roadmap; this session commits after each task.

| ID | Task | Acceptance check | Depends | Touches |
|---|---|---|---|---|
| M0-T1 | Branch + plan + docs bookkeeping | `M0-foundation` exists; plan saved as `docs/plans/2026-11-28-m0-foundation.md`; roadmap has M0 `doing`, these tasks, NOW/NEXT, O-2 `done` and O-22; D-022…D-029 logged; engineering.md (models, D-027), workflow §5/§6/§7, ui.md (layout) and the roadmap's M0 row (no CI) updated | none | docs/ |
| M0-T2 | Backend scaffold | uv installed; `ruff check`, `ruff format --check`, `mypy app`, `pytest` pass; `GET /health` → 200 locally; tests show: `/health` touches neither DB nor LLM; an unhandled error returns the friendly JSON **with** CORS headers for `Origin: http://localhost:5173`; all three secret values are redacted from app, `httpx` and `uvicorn` logs; `/docs` and `/openapi.json` are off in production | T1 | backend/, .gitignore |
| M0-T3 | LLM client | Offline tests pass with `ALLOW_MODEL_REQUESTS=False`. Request-capture tests (`httpx.MockTransport`) for both model names prove the outgoing request: path `/v1/messages`; no `tool_choice` of `any` or a named tool; `output_config.effort` present; `max_tokens` set; no `temperature`, `top_p` or `top_k`. The SDK runs with `max_retries=0`; the single retry layer is unit-tested (429/5xx, jitter, `retry-after` capped at 20 s, budget errors never retried) | T2 | backend/app/llm.py, tests |
| M0-T4 | Live gateway checks + spend | Script run **once**; spend read before and after (difference reported); results recorded in hackathon.md, including which structured-output mode works on each model (and `llm.py` set to it); any engineering.md rule change logged as a decision first; M0 stays under $2 | T3 | backend/scripts/, backend/app/llm.py, docs/ |
| M0-T5 | Neon memory store | Migration `001` creates the tables; the runner is idempotent and lock-protected; helper tests pass against the local Postgres 18 (`TEST_DATABASE_URL`); a test shows "DB down at boot, back later → schema applied and helpers work"; locally the app starts with `DATABASE_URL` and logs "migrations applied"; with no DB, `/health` stays 200 | T2 | backend/app/db.py, backend/migrations/ |
| M0-T6 | React UI shell | `npm run lint`, `typecheck`, `test`, `build` pass; in the built-in browser at desktop and mobile widths, the shell matches the Sage theme, and the loader shows the three states: waking (backend off), ready (backend on), "try again" after ~90 s; no console errors from app code | T1 | frontend/ |
| M0-T7 | Local secret scan | `secret_scan.py` passes over tracked files and the full git history; it runs before every push | T2 | backend/scripts/ |
| M0-T8 | Smoke-test script | Passes against local servers; the same command targets live URLs | T2, T6 | backend/scripts/smoke.py |
| M0-T9 | Docs to match reality | CLAUDE.md "Stack at a glance" (commands) and "Repo layout"; `.env.example` lists every name; short README (what it is, run locally); hackathon.md env-var names and deploy notes. Stale facts fixed: O-3 "Python 3.12+", O-12 "key in Vercel" (→ Render), hackathon.md "three env vars" in Vercel | T2–T8 | CLAUDE.md, README.md, .env.example, docs/ |
| M0-T10 | Independent code review | Fresh reviewer (workflow §3) on `git diff main...M0-foundation`; valid findings fixed; local gates and the secret scan green again; owner told what was applied or rejected | T1–T9 | any |
| M0-T11 | **Merge + deploy + live smoke test (last)** | `main` = reviewed branch; Render and Vercel deploy from `main`; smoke test passes on the live URLs, both commits = `main` HEAD; private window: no login, themed shell, wake-up works; applicable rubric [F] items hold (no crash path with the backend down, secrets server-side only, friendly errors, no half-built controls); owner signs off; roadmap M0 `done` | T10, owner actions | render.yaml, docs/roadmap.md |

## Details

### Repo layout (new)
```
backend/   pyproject.toml, uv.lock, .python-version (3.14)
           app/ main.py · config.py · llm.py · db.py · logging.py
           migrations/001_init.sql
           scripts/ gateway_check.py · smoke.py · secret_scan.py
           tests/
frontend/  Vite React TS app; src/theme.ts is the single tokens file
render.yaml
```
`.gitignore` gains: `.venv/`, `node_modules/`, `dist/`, `__pycache__/`, `.pytest_cache/`, `.mypy_cache/`, `.ruff_cache/`.

### Backend (T2)
- **FastAPI** with `GET /health` → `{"status":"ok","commit":<RENDER_GIT_COMMIT or "dev">}`. No DB, no LLM (D-017, D-019). In production, `/docs` and `/openapi.json` are off.
- **Config:** `pydantic-settings` with `env_ignore_empty=True`. It reads env vars and, locally, the repo-root `.env.local`. `LITELLM_BASE_URL`, `LITELLM_API_KEY` and `DATABASE_URL` are `SecretStr`. A missing value fails only the feature that needs it, with a message that never shows a value.
- **CORS:** allow only `FRONTEND_ORIGINS` (comma-separated; dev default `http://localhost:5173`).
- **Errors:** catch-all middleware added *inside* the CORS middleware, so the friendly `{"error": …}` reaches the browser. Details go to server logs only.
- **Logging (secrets never in logs):**
  - The `httpx`, `httpcore` and `anthropic` loggers are set to WARNING (httpx logs full request URLs at INFO).
  - A redaction filter, attached to every handler through the log config passed to uvicorn, replaces the key, the base URL, the full `DATABASE_URL` and its password with `[redacted]`.
  - Scripts catch every exception and print only the redacted class and message.

### LLM client (T3), following engineering.md's gateway rules
- `app/llm.py` defines `SONNET = "claude-sonnet-5-5"` and `HAIKU = "claude-haiku"`. `get_model(alias)` returns an `AnthropicModel` with an **explicit profile per alias**, so `claude-haiku` (a gateway name, unknown to Pydantic AI) and Sonnet 5.5 both get the right behaviour: no forced tool choice, thinking handled correctly.
- All models share one `AsyncAnthropic(base_url=<LITELLM_BASE_URL minus /v1>, api_key=…, max_retries=0, timeout=90 s)`.
- **Default model settings per alias:** explicit `max_tokens` sized for thinking, and `anthropic_effort` on every call. No temperature, top_p, top_k or forced `tool_choice`.
- **Structured output:** the mode is chosen in code per model (Prompted output, or Tool output that never forces a tool call), because Native JSON from Sonnet arrives fenced through the gateway. T4 confirms the choice.
- **One retry layer, in our code:** Pydantic AI's retry transport (tenacity) on 429 and 5xx, with jitter, honouring `retry-after` capped at 20 s. A budget error is never retried and maps to a typed `BudgetExceeded`.
- A helper logs the `model` (non-streamed responses only; the streamed one is an internal AWS identifier) and usage per call, to server logs only.
- `tests/conftest.py` sets `ALLOW_MODEL_REQUESTS=False`.
- Built with the `ai:building-pydantic-ai-agents` skill, so the code uses current v2 APIs.

### Live gateway checks (T4, D-022)
`uv run python scripts/gateway_check.py` reads the env vars by name, never prints them, and redacts them from any error text. It is opt-in and never runs as part of the tests. Steps:
0. Read the key's spend from LiteLLM `/key/info`; print only `spend` and `max_budget`. If the endpoint is blocked, sum token usage instead.
1. A Pydantic AI round trip on Haiku: one tool call + validated structured output, per output mode.
2. Sonnet at `effort: low`: a tool loop with thinking blocks passed back unchanged (the main agent's M1 path), plus structured output.
3. `cache_control` on Haiku: a ~5k-token prefix, two identical calls; record `cache_creation_input_tokens` and `cache_read_input_tokens`.
4. With the `--rate-limit` flag only: a burst of ~65 minimal Haiku calls to capture the 429 shape and `retry-after`.
5. Read spend again; report the difference.

**Dropped from hackathon.md's list:**
- `strict: true` on tools: Pydantic AI validates tool arguments anyway.
- The `reasoning` field: engineering.md already bans it.

The budget-error shape comes from LiteLLM's docs, marked *unverified* (it can't be triggered safely). Expected cost < $0.20.

### Neon memory store (T5, D-019, D-024)
- **Driver:** sync psycopg 3 through `asyncio.to_thread`. Connections are short-lived (`ConnectionPool(min_size=0, max_idle=60)` or one per operation), so open connections never keep Neon's compute awake (100 compute-hours a month on the free plan). Settings: `connect_timeout=10`; `prepare_threshold=None` for Neon's pooled endpoint.
- **Schema (`001_init.sql`):**
  - `schema_migrations(version text pk, applied_at timestamptz)`
  - `sessions(id uuid pk, title text, created_at timestamptz)`: the public chat list (D-020).
  - `run_history(id bigint identity pk, session_id uuid fk, agent text, kind text, data jsonb, created_at)`, index `(session_id, id)`. Events, messages and artifacts; an artifact's ref is its row id (engineering.md rule 7).
  - `knowledge(kind text, subject text, version int, data jsonb, updated_at, pk(kind, subject))`. Only the main agent writes here; the version supports `based_on: kind@version`. M0 creates the table only; its helpers come with M1's first writer.
  - The D-020 demo flag is left out until the M1 plan decides it (added then by an additive migration).
- **Helpers:** create and list sessions; append and read `run_history`.
- **Migrations:**
  - Applied by a background task at start-up that retries with backoff, and again on first DB use if they're still pending. The port opens immediately, and one Neon hiccup at boot never disables the DB for the rest of judging.
  - Each file runs in one transaction under `pg_advisory_xact_lock`, so a local run and Render can't race.
- **Tests:** they use only `TEST_DATABASE_URL`, and refuse any host other than localhost. They run against the local Postgres 18 (same major version as Neon) and are skipped when it isn't set.

### React UI shell (T6, ui.md)
- Vite + React + TypeScript, exact pins. Fonts self-hosted via `@fontsource-variable/inter` and `@fontsource/ibm-plex-mono`.
- `src/theme.ts` holds every token from ui.md and writes them as CSS variables at start-up. Components use CSS Modules and `var(--token)` only.
- **Layout (D-025):**
  - A header with the name and a one-sentence tagline.
  - Chat and graph split 50/50. The chat panel shows its empty state; the composer and sessions drawer are **hidden** until M1 wires them (no dead controls).
  - The graph panel shows the idle orchestrator hub on the grid floor.
  - Stacks vertically on narrow screens.
- **Wake-up loader:** a `useBackendStatus` hook pings `/health` on load with a ~5 s per-try timeout, retries every few seconds, shows "try again" after ~90 s, and treats any failure as "waking". A banner explains the wait. Unit-tested with fake timers.
- `VITE_API_BASE_URL` (public backend URL, not a secret) is the only `VITE_*` variable. The build injects the commit (`VERCEL_GIT_COMMIT_SHA`, else `dev`) through Vite `define`, for the smoke test.

### Local secret scan (T7; no CI in M0, D-029)
`scripts/secret_scan.py` searches tracked files and the full `git log -p` for two things. It prints only the file or commit, never a value. It runs before every push, in T10 and in T11.
- The strict pattern `\bsk-[A-Za-z0-9_-]{20,}`. The docs mention `sk-` literally, so a loose pattern would fail at once.
- The real key, base URL and `DATABASE_URL`, read from env by name.

### Smoke test (T8)
`uv run python scripts/smoke.py --frontend <url> --backend <url> --expect-commit <sha>` (it runs `git fetch` first when no sha is given). It checks:
- the frontend returns 200 with the app title, and its bundle carries the expected commit;
- the bundle contains no `sk-` key, gateway base URL or DB credentials (compared in-process, never printed);
- `/health` returns 200 within 90 s (wake-up), with the expected commit;
- CORS allows the frontend origin and rejects a foreign one;
- `/docs` returns 404.

No LLM calls.

### Deploy (T11, last)
1. Local gates and the secret scan green → local `git merge --no-ff M0-foundation` into `main` → push `main` (`gh` isn't installed, so no PR).
2. **Render, from the Blueprint (`render.yaml`):**
   - Free web service, region Singapore, `rootDir: backend`. Render's native uv: build `uv sync --frozen --no-dev`, start `uv run --no-sync uvicorn app.main:app --host 0.0.0.0 --port $PORT`, `healthCheckPath: /health`.
   - Env vars: `PYTHON_VERSION` (full `3.14.x`), `UV_VERSION` (pinned), `UV_PYTHON_DOWNLOADS=never`. Secrets with `sync: false` (owner pastes them): `LITELLM_BASE_URL`, `LITELLM_API_KEY`, `DATABASE_URL`, plus `FRONTEND_ORIGINS`.
   - Auto-deploys from `main`.
3. **Vercel:** import the repo, Root Directory `frontend`, Vite preset, `VITE_API_BASE_URL` = Render URL, production branch `main`.
4. Set `FRONTEND_ORIGINS` on Render to the Vercel production domain → redeploy.
5. Run the smoke test against the live URLs; private-window check; owner sign-off. The live URLs are not written into the repo until M7 (D-028).

## Risks and fallbacks

| Risk | Fallback |
|---|---|
| Pydantic AI still sends a forced tool choice or fenced JSON | Request-capture tests catch it offline; switch the output mode or adjust the profile. Last resort: D-015's plain Anthropic SDK + Pydantic |
| `/key/info` blocked for user keys | Sum token usage from the script's runs |
| Neon compute-hours drained by idle connections | Short-lived connections; `/health` never queries the DB |
| Neon unreachable at boot | Background migration retry + on first use; `/health` unaffected |
| Dev rows in the live DB (D-024) | M7 cleanup item; tests never use `DATABASE_URL`; migrations additive only |
| Render cold start (~30–60 s) | Wake-up loader now; pinger on the final day (O-21) |
| Organizers reject the Anthropic format (O-16) | The model is built in one module (`llm.py`), so a switch is a single-file change |

## Verification (end to end)
- **Local gates:**
  - backend: `uv run ruff check . && uv run ruff format --check . && uv run mypy app && uv run pytest`
  - frontend: `npm run lint && npm run typecheck && npm test && npm run build`
  - `secret_scan.py`
- **In the browser:** both servers running; the shell checked in the built-in browser (desktop + mobile, backend off/on).
- **Before every push:** all local gates + `secret_scan.py` pass (no CI, D-029).
- **Live:** `smoke.py` against both production URLs; private window, no login; no app console errors; Render logs show migrations applied and no secret values.
- **Spend:** M0 total under $2 (D-022), reported to the owner.

## Appendix A: proposed allowlist (O-4, the owner adds it)

`.claude/settings.json`: `"defaultMode": "acceptEdits"`, with rules for both the Bash and PowerShell tools.

**Allow** (prefix rules):
- frontend: `npm --prefix frontend ci`, and `npm --prefix frontend run` with `lint`, `typecheck`, `test`, `build` or `dev`
- backend: `uv sync --directory backend`, and `uv run --directory backend` with `pytest`, `ruff check`, `ruff format` or `mypy`
- git (local only): `git status*`, `git diff*`, `git log*`, `git branch` (list only, no wildcard, so no `-D`), `git switch *`, `git add *`, `git commit *` (this also allows `--amend` and `--no-verify`; local only)

**Deny:** `Read(./.env.local)` and `Read(./docs/official/**)`.

**Deliberately not allowed** (they keep prompting): `git push`, `git merge`, package installs (`npm install <pkg>`, `uv add`), `gateway_check.py` (spends budget), `secret_scan.py` (reads secrets).

**Trade-off:** test and npm-script rules run code Claude writes, which is normal for a dev allowlist. That's why only exact script names are listed, not `npm run *`.

## Changes during implementation

Recorded so this plan and the code don't disagree. The decision log (D-026, D-030) is canonical.
- `app/logging.py` became `app/log_setup.py` (no clash with Python's `logging`).
- Retries: our own small `httpx2` transport instead of Pydantic AI's tenacity one, which is deprecated for this SDK and can't read a 429's body; no `retries` extra. A wait beyond 20 s returns the error at once. Errors are classified (`classify_llm_error`) rather than raised as a typed `BudgetExceeded`.
- Structured output uses output tools on both models (D-030), after native JSON failed on Haiku in T4.
- Migrations: all pending files run in one transaction (not one per file); a broken file is reported as "migration failed", not "unreachable".
- Database: one connection per operation, no pool (`psycopg-pool` dropped).
- Frontend lint: oxlint (the Vite template's linter), not ESLint.
- `/health` also answers HEAD and reports in-memory `db` and `llm` flags for the smoke test.
- Render redeploys only when `backend/` changes, so T11's check is "the backend runs `main`'s backend code", not "the backend commit equals `main` HEAD".
- `render.yaml` was written in T9 (not T11) so the T10 code review covered it.
