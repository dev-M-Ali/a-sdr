# A-SDR — Artificial Sales Development Representative

A multi-agent AI web app that does a company's outbound sales and marketing work: finds leads, writes personalized cold emails, creates social posts, analyses competitors and plans campaigns. Built as a solo entry for SSI's **Agent-A-Thon 2026**. Submissions close **Mon 30 Nov 14:00 PKT** (hard deadline).

**Owner:** the human project owner. The idea and every product decision are theirs: Claude proposes, the owner decides.

> **Start every session at [docs/roadmap.md](docs/roadmap.md) (NOW / NEXT), then [docs/GUIDE.md](docs/GUIDE.md).** The guide maps each doc to the tasks it serves. Read only the docs your task needs.

## The goal: win on the rubric

Technical and commercial stakeholders open the live URL **on their own** (no presenter) and judge it in two steps.

**Step 1, a pass/fail filter. Failing any check means out before scoring:** own individual work · live on a public URL · **works end to end** · no client or internal data · safe agent settings · **app stays up, no crashes** · no API key in the code · agentic, not a single prompt · **public GitHub repo that matches the app**.

**Step 2: 5 criteria, scored 1–10 each (/50), weighted equally:**

| Criterion | Judges ask | What it means for A-SDR |
|---|---|---|
| Completeness (incl. multi-agent orchestration) | Does it work end to end? | Agents plan, call real tools/APIs, hand work to each other. Nothing half-built on screen. |
| Creativity & uniqueness | Is the idea fresh and specific? | A specific angle, not a generic "AI SDR": a visible sales team turning one brief into a full go-to-market, as SSI's own SDR (D-037, D-038). |
| Technical execution | Clean build, sensible agents, API key out of the code? | Clean public repo, clear agent roles, zero secrets in git. |
| Presentation & live product | Live, public and easy to demo? | Self-explanatory UI, agents' work visible, no login wall, live until mid-December. |
| Business value | Would someone at SSI or a client actually use it? | Real SDR pain solved; output a salesperson would actually send. |

Full rubric, filter and the pre-submit checklist: [docs/rubric.md](docs/rubric.md). **Every plan names the criteria it serves; nothing is "done" until it passes the checklist items that apply.**

## Hard rules

From the event; breaking them risks the entry. This is the only full copy: other docs link here. Cite rules by name, not number.

- **Public or made-up data only.** Never client, customer or internal SSI data, not even in tests, seeds or screenshots.
- **Secrets.** The LiteLLM key, base URL and every third-party key (scraping, search, email, image) live in env vars only: `.env.local` locally, host settings in prod. Never in code, README, screenshots, logs, prompts or any `VITE_*` variable (Vite ships those to the browser). Call them from the Python backend only; agent LLM calls go through the LiteLLM key. **Claude never handles secret values:** the owner puts them in place, code reads them by name, and `.env.example` lists the names only. **If a key leaks, tell the organizers immediately** (git history keeps it).
- **Safe agent settings (Claude's side).** Claude Code runs in **Accept Edits** mode (plan mode is fine for planning). Never change the permission mode or add permission allow rules: propose them to the owner. If a session finds itself in auto or bypass mode, tell the owner.
- **No login.** Live on a public URL that evaluators use without a login; no login or user management at all (D-007).
- **App stays up through judging (until mid-December):** no crashes. Deploy only from the GitHub repo (private until M9, D-028), so the repo always matches the app.
- **Working core first, then stretch.**
- **LiteLLM budget: $25 in total, no refills, and it must last through judging.** Limit: 60 requests/min, shared by all judges at once. Development and eval calls spend the same $25: use the cheap model and small tests, and never leave live loops running.

Owner-side rules (individual entry, the owner's tool settings): [docs/rubric.md](docs/rubric.md#step-1-the-filter-passfail-before-any-scoring). Event details and platform limits: [docs/hackathon.md](docs/hackathon.md).

## How we work

Full mechanics: [docs/workflow.md](docs/workflow.md).

- **Approved milestone plans run without stopping.** The owner approves one plan per milestone ([roadmap](docs/roadmap.md#milestones)). Tasks specified in an approved plan are built without a new plan or approval.
- **Off-plan or risky work goes back to planning and the owner.** That is anything that changes a contract in `docs/agents/`, adds a dependency, paid API or external service the approved plan doesn't list, touches secrets, permissions or deploy configuration, or goes beyond the plan's scope or acceptance checks.
- **Size off-plan work first.** This rule overrides any skill's "always brainstorm first" trigger. When unsure, pick the larger size.
  - **Small** (minor UI tweak, bug fix, copy change): act directly, no plan; use judgment.
  - **Medium** (a feature, a screen, a change to one agent): use **plan mode** to write a detailed plan first.
  - **Large or risky/shaky** (a milestone, a new agent, orchestration, memory, scheduler, anything cross-cutting or unclear): run **`/superpowers:brainstorming`** to produce the plan.
- **Core flows first (D-046).** Non-core flows (limits and their edge cases, refunds, rare failure paths) get the easiest option that is safe and keeps the app up; spend the time on what the judges see.
- **Every plan gets an independent review (protocol below), then the owner's approval, before implementation.**
- **Every spec or plan opens with a TL;DR** (goal, rubric criteria served) **and a high-level flow** (a diagram or ≤10 bullets), before any detail. The owner reads these first.
- **Owner queue.** When work needs the owner (a decision, an account, a key), add it to the [owner queue](docs/roadmap.md#owner-queue) with what it blocks, ahead of need, and move on to unblocked work. Ask whenever the owner's input makes the product better.
- **Code-quality gates replace human diff review:** build, typecheck, lint and tests before every push; a smoke test on the live URL after each slice; an independent code review before each slice merges; the owner signs off the live app at each milestone's end. Details: [Definition of done](docs/workflow.md#5-definition-of-done).
- **New agent:** run **`/anthropic-skills:prompt-engineer`** to define its personality and system prompt ([engineering.md](docs/engineering.md#prompts)); record the result in its agent doc.
- **One agent working end to end, deployed and polished, before starting the next** (judges' advice; waived for M3 and M4, built in parallel, D-023). Every flow shows orchestration: main agent → subagent. M1 builds the main agent and its shared tools as the base; the first complete flow ships in M2 (D-033). Polish counts as much as features.
- **The UI is a first-class feature.** Evaluators use the app alone, so the UI does the presenting. See [docs/ui.md](docs/ui.md).
- **Agent work follows [docs/engineering.md](docs/engineering.md)** (binding). [docs/research/](docs/research/) is background only.
- **Keep docs true:** update the [roadmap](docs/roadmap.md) when a task starts or finishes; update an agent's doc whenever its interface changes; log decisions in [docs/decisions.md](docs/decisions.md).
- **Specs and plans go in `docs/plans/`** (this overrides skill defaults such as `docs/superpowers/...`).
- **After the final submission, production is frozen:** no pushes to the deployed branch at all; the organizers allow no fixes after the deadline (D-006).

### Independent review protocol

The reviewer must form its own judgment: two earlier review passes missed an issue because the summoner passed its own context in.

- Spawn a **fresh** subagent, never a fork (a fork inherits this conversation).
- Its prompt contains **only**: its role (independent expert reviewer), the path(s) to review, the owner's request **verbatim** where relevant, and an instruction to read `CLAUDE.md`, `docs/GUIDE.md` and any docs/code it needs by itself.
- **Never include** your summary of the work, your rationale, what you think is fine or risky, earlier review findings, or any conclusion.
- Ask for mistakes, pitfalls, rubric/rule violations, simplifications and improvements, each with severity and evidence.
- Judge each finding on its merits (neither apply blindly nor dismiss defensively), then tell the owner what you applied, what you rejected, and why.
- A re-review uses a new fresh reviewer, again without earlier findings.
- A skill's built-in self-review never replaces this review.

## Stack at a glance

- **Backend:** Python 3.14 + FastAPI on Render (D-017); agents built with Pydantic AI, calling the gateway in the Anthropic format (D-015); `uv`, sync psycopg (D-026).
- **Memory:** Neon Postgres with JSONB documents (D-019); one database for dev and prod (D-024).
- **Frontend:** React + TypeScript + Vite on Vercel (D-017).
- **Models**, through the organizers' LiteLLM gateway (required; it runs Claude on AWS Bedrock): `claude-sonnet-5-5` for the main agent, `claude-haiku` (Haiku 5.5) by default for every subagent (D-027). No image model. Model clients live in `backend/app/llm.py`; each agent's model is chosen by a `MODEL_*` env var defined in `backend/app/config.py` (D-032).
- Host limits that shape the design: [docs/hackathon.md](docs/hackathon.md#platform-limits).

**Quality gates, run locally before every push** (no CI, D-029). Each command must pass:
```
backend/:  uv run ruff check .    uv run ruff format --check .    uv run mypy app tests scripts evals
           uv run pytest          uv run python scripts/secret_scan.py
frontend/: npm run lint    npm run typecheck    npm test    npm run build
```
- **Run locally:** `uv run uvicorn app.main:app --port 8000` in `backend/`; `npm run dev` in `frontend/`.
- **Smoke test** (after each deploy): `uv run python scripts/smoke.py --frontend <url> --backend <url>` (add `--expect-recorded` once the recorded run is pinned).
- **Live gateway check** (spends budget; only when the gateway's behaviour is in question): `uv run python scripts/gateway_check.py`.
- Database tests need `TEST_DATABASE_URL` (a local Postgres 18 database) and are skipped without it.

## Repo layout

```
CLAUDE.md            this file, loaded every session
docs/roadmap.md      NOW/NEXT, owner queue, milestones, current tasks
docs/GUIDE.md        doc map: read after the roadmap, then only what you need
docs/engineering.md  binding rules for building agents
docs/agents/         one contract doc per agent (+ template)
docs/plans/          dated specs and plans
docs/research/       background research (not binding)
backend/app/         FastAPI app: main (health, CORS, errors), config, llm (gateway models),
                     db (memory store), log_setup (secret redaction), api (chat routes, SSE),
                     runs (run engine, event hub), limits (visitor limits), run_errors
backend/app/agents/  main agent (prompt, SSI profile, brief schema), handoff (the subagent pattern),
                     emailer (the Emailer subagent), lead_finder (the Lead Finder subagent),
                     competitor_analyst (the Competitor Analyst subagent), battlecard (its
                     schema), profile (SSI's numbered profile lines), prompts/ (system prompts)
backend/app/checks/  code checks (source check, email gate, competitor check)
backend/app/tools/   shared tools (web_search: Tavily, source registry, search caps;
                     leads: Hunter.io lookups, lead cache, email masking)
backend/migrations/  SQL migrations, applied at start-up; additive only (D-024)
backend/scripts/     gateway_check, secret_scan, smoke, pin_recorded (the recorded run, D-057), reset_db (M9 cleanup)
backend/evals/       live eval cases per agent (spend budget; results gitignored)
backend/tests/
frontend/src/        React app; theme.ts is the single tokens file (ui.md); chat/ holds the
                     event types, reducer, API client and the live-stream hook
render.yaml          Render Blueprint for the backend
```

## Owner's general instructions

- The owner steers remotely (Remote Control) and makes the major decisions; Claude does most of the development.
- Batch what you need from the owner into the owner queue, ahead of time, rather than stopping work.
- Docs quality is critical: they are the base of the project. Keep them true, lean and binding; one fact in one place.
- Best product first: ask the owner to step in whenever that makes the product better.

## Open decisions

All open decisions and owner actions: the [owner queue](docs/roadmap.md#owner-queue).

---

## Behavioral guidelines

Behavioral guidelines to reduce common LLM coding mistakes. Merge with project-specific instructions as needed.

**Tradeoff:** These guidelines bias toward caution over speed. For trivial tasks, use judgment.

### 1. Think Before Coding

**Don't assume. Don't hide confusion. Surface tradeoffs.**

Before implementing:
- State your assumptions explicitly. If uncertain, ask.
- If multiple interpretations exist, present them - don't pick silently.
- If a simpler approach exists, say so. Push back when warranted.
- If something is unclear, stop. Name what's confusing. Ask.

### 2. Simplicity First

**Minimum code that solves the problem. Nothing speculative.**

- No features beyond what was asked.
- No abstractions for single-use code.
- No "flexibility" or "configurability" that wasn't requested.
- No error handling for impossible scenarios.
- If you write 200 lines and it could be 50, rewrite it.

Ask yourself: "Would a senior engineer say this is overcomplicated?" If yes, simplify.

### 3. Surgical Changes

**Touch only what you must. Clean up only your own mess.**

When editing existing code:
- Don't "improve" adjacent code, comments, or formatting.
- Don't refactor things that aren't broken.
- Match existing style, even if you'd do it differently.
- If you notice unrelated dead code, mention it - don't delete it.

When your changes create orphans:
- Remove imports/variables/functions that YOUR changes made unused.
- Don't remove pre-existing dead code unless asked.

The test: Every changed line should trace directly to the user's request.

### 4. Goal-Driven Execution

**Define success criteria. Loop until verified.**

Transform tasks into verifiable goals:
- "Add validation" → "Write tests for invalid inputs, then make them pass"
- "Fix the bug" → "Write a test that reproduces it, then make it pass"
- "Refactor X" → "Ensure tests pass before and after"

For multi-step tasks, state a brief plan:
```
1. [Step] → verify: [check]
2. [Step] → verify: [check]
3. [Step] → verify: [check]
```

Strong success criteria let you loop independently. Weak criteria ("make it work") require constant clarification.

---

**These guidelines are working if:** fewer unnecessary changes in diffs, fewer rewrites due to overcomplication, and clarifying questions come before implementation rather than after mistakes.

*(Source: Andrej Karpathy — https://github.com/multica-ai/andrej-karpathy-skills/blob/main/CLAUDE.md)*
