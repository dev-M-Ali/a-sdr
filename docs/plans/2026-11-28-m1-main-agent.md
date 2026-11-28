# M1 Main agent + web search: plan

## TL;DR

**Goal:** A-SDR's main agent working end to end as SSI's SDR. A visitor names a company. The agent shows its plan, searches the web, and returns a **sourced prospect brief**: what the company does, recent signals, and why SSI's services might fit now (D-041). Everything streams live into the chat and the "Agents at work" panel. The milestone also adds the chat input, the chats sidebar (D-031), starter cards and the visitor limits (D-040).
**Rubric criteria served:** Completeness (a real plan, real tool calls, a code check on every cited fact), Presentation (live streaming, a self-demoing first screen, designed states), Technical (a resumable run engine, typed public events, caps in code, no secrets), Business value (a brief an SDR would actually use before outreach).
**How judges will see it:** they click a starter card or type a company name. The plan appears, then each web search as a node on the graph, then the brief with a source on every fact and a "source check" badge.

**High-level flow**
1. **1a, plumbing:** run engine (background run, saved event log, live stream, A in the brainstorm), main agent with its plan tool, chat UI and sidebar, visitor limits. Deployed and checked live.
2. **1b, research:** the shared `web_search` tool (Tavily), the prospect brief, the code **source check**, starter cards, evals, and the measured cost per run. Deployed and checked live.
3. **1c, reliability and polish:** the roadmap's reliability checks on the live app, then the [Definition of done](../workflow.md#5-definition-of-done) and the owner's sign-off.

**Decisions you need to make (none blocks 1a):**
- **Live reasoning summaries** ([ui.md proposal](../ui.md#proposals-the-owner-decides)): show the agent's short thinking summary next to each step, at no extra LLM call. Recommended: **yes, in 1c**, and dropped if it misbehaves through the gateway.
- **Starter-card companies:** I pick three real, mid-size companies with plenty of public news in SSI's industries (fintech, healthcare, retail) in T9 and show them to you. Swap any you like.

## Context

M0 built the skeleton on `M0-foundation` (deploy pending, O-24): FastAPI `/health`, `app/llm.py` (Pydantic AI → gateway, retry layer, error classes), `app/db.py` (Neon; `sessions`, `run_history`, `knowledge`), the React shell (theme, wake-up loader, empty chat and graph panels), secret scan and smoke test. M1 works on `M1-main-agent`, cut from `M0-foundation`; it merges `main` in once M0 lands there.

The owner settled M1's inputs on 2026-11-28: dev cap $5 in total (D-036), angle (D-037), SSI as the demo company (D-038), principles (D-039), research proposals (D-040), the deep-dive (D-041), Tavily for web search (O-14), and `TAVILY_API_KEY` added by name (done). The owner said to go ahead with the plan after the run-model question, so this plan takes the recommended option A.

**Spec:** brainstorming produced this plan at the owner's request ("create your dev plan"). The design section below is the spec (workflow §2), following M0's single-file precedent.

## Decisions to log (T1)

| New ID | Decision |
|---|---|
| D-042 | **Run model: background run + saved event log + live stream.** Sending a message starts the run as a server task and returns at once. Each step is saved to `run_history` and pushed live over Server-Sent Events (SSE). Text deltas stream live but are not saved; the finished message is. A refresh or a second tab replays the saved events, then follows live. A server restart marks the run `interrupted`. |
| D-043 | **Web search: Tavily**, called over plain HTTP with `httpx2` (no SDK, no new dependency), `basic` depth (1 credit), at most 5 results. Fallback: Exa behind the same tool interface. Owner's choice (O-14), from a comparison on 2026-11-28: 1,000 free searches a month that refill, no card, quotable text, no storage limits. |

## Owner actions

| When | Action |
|---|---|
| Now (O-14) | Create the Tavily account; put the key in `.env.local` as `TAVILY_API_KEY`. |
| Before T7 (O-24) | M0 merged to `main` and deployed. |
| T11, when I ask | Paste `TAVILY_API_KEY` into Render's environment screen (the Blueprint lists it, `sync: false`). |
| Any time before T13 | Yes/no on live reasoning summaries; swap starter companies if you like. |
| T14 | Sign off the live app. |

**Approving this plan also approves:** Claude merging each slice into `main` and pushing it (after the local gates and an independent code review), which auto-deploys; the `render.yaml` changes below; and live LLM and Tavily calls within the budget below.

## Design

### Architecture

```
Browser (Vercel)                              Backend (Render, one instance)
 Sidebar ── GET /api/chats ──────────────────► chats list (Neon)
 Composer ─ POST /api/chats/{id}/messages ───► limits ─► start run task ─► 202 {run_id}
 EventSource GET /api/chats/{id}/events ◄───── replay saved events (Neon) + live RunHub
                                                 │
                                   run task ─────┤ main agent (Pydantic AI, Sonnet)
                                                 │   tools: plan_update, web_search (Tavily, 1b)
                                                 │   output: ProspectBrief | text
                                                 ├► source check (code) on the brief
                                                 └► public events ─► run_history + RunHub
```

New backend modules: `app/runs.py` (run task, RunHub, event mapping), `app/api.py` (routes, SSE), `app/limits.py`, `app/agents/main_agent.py` (+ `prompts/main_agent.md`, `ssi_profile.md`), `app/tools/web_search.py`, `app/checks/sources.py`. New frontend: `Sidebar`, a live `ChatPanel`, `BriefCard`, a live `GraphPanel`, `useChatStream` (EventSource + reducer), hash routing (`#/chat/<id>`) so a refresh reopens the chat.

### Data (migration `002`, additive, D-024)

- `runs(id uuid, session_id → sessions, status text, created_at, finished_at, usage jsonb, messages jsonb)`. `status`: `running | done | failed | interrupted`. `messages` holds Pydantic AI's history for the next turn (`ModelMessagesTypeAdapter`, thinking blocks byte-for-byte). It is **private**: never sent to the browser, because the gateway's responses can carry an internal AWS model id ([Security](../engineering.md#security)).
- `run_history` (exists) holds **public events only**, one row each. An artifact's reference is its row id (orchestration rule 7).
- At start-up, any `running` row is set to `interrupted`: one instance, so it can only be a dead run.
- A chat's next turn loads the `messages` of its last 6 finished runs.

### Public events (the backend ↔ UI contract; T1 copies it into the agent doc)

Each event has `type`, `run_id`, and `id` when saved. Every field is typed and allow-listed; no raw provider errors, headers, model names or budget figures.

| type | Saved | Payload |
|---|---|---|
| `user_message` | yes | `text` |
| `run_started` | yes | |
| `plan` | yes | `steps: [{title, status: pending\|doing\|done}]` |
| `tool_started` | yes | `call_id`, `tool` (`web_search`), `summary` (e.g. `Searching the web: "Acme funding 2026"`, capped at 120 chars) |
| `tool_finished` | yes | `call_id`, `status: ok\|failed`, `summary` ("5 results from 4 sites"), `sources: [{title, url}]` |
| `text_delta` | no | `text` (assistant text as it streams) |
| `message` | yes | `text` (the finished assistant message) |
| `brief` | yes | `brief` (the checked ProspectBrief), `check` (below) |
| `run_finished` | yes | `status`, `error_kind` (when failed), friendly `message` |

On subscribe, the hub also sends a `text_snapshot` of the run's partial text, so a refresh mid-answer loses nothing. An SSE comment heartbeat goes out every 10 s. Each saved event's SSE `id` is its row id, so the browser's automatic reconnect (`Last-Event-ID`) resumes exactly.

### Main agent

- **Model:** `main_agent_model()` (Sonnet, D-027), effort `medium`, `max_tokens` 12,000, streamed (the M0 carry-over: a non-streamed Sonnet call can outlast the 90 s timeout).
- **Prompt:** generated with `/anthropic-skills:prompt-engineer` (D-004) from engineering.md's skeleton and constraints. It is SSI's SDR: concise, factual, B2B. In scope: researching a named company as a prospect for SSI, questions about SSI's services, follow-ups in the same chat. Anything else gets a short refusal and a pointer to what it can do. It never claims to send anything.
- **SSI profile:** `ssi_profile.md`, about 10 lines from ssidecisions.com's home page (owner: "very brief"). Strategic Systems International: 30 years in business; AI services, data and analytics, cloud, digital consulting, software development, Industry 4.0; "Smart Pods" (human + AI teams); industries from financial services to manufacturing; OpenAI Select Partner, ISO 27001. It sits in the stable prompt prefix (cacheable). The brief's fit section may cite only this profile for SSI facts.
- **Tools:**
  - `plan_update(steps)`: states or revises the plan. For a deep-dive, the agent calls it first, in the same response as its first searches, so it costs no extra request. It becomes a `plan` event.
  - `web_search` (1b, below).
- **Output:** `[ProspectBrief, str]`. A brief for a deep-dive (an output tool, D-030); plain text for anything else (clarifying questions, refusals, follow-up answers).
- **ProspectBrief** (Claude's schema subset, no min/max):
  - `company`, `website` (or null);
  - `about: [Fact]` (what they do);
  - `signals: [Signal]` (recent funding, hiring, launches, expansion, leadership or partnerships, each with an optional date);
  - `fit: {explanation, verdict: strong|possible|weak|insufficient_evidence, ssi_services: [enum of the profile's six services]}` (explanation before verdict);
  - `angle` (one or two sentences: how SSI could open the conversation);
  - `gaps: [str]` (what wasn't found).

  `Fact` and `Signal` each carry `text`, `quote` (verbatim from a search result) and `source_url`.
- **Stops:** a response ending in `max_tokens` (`finish_reason` `length`) or a refusal (`content_filter`) fails the run with a friendly message (the M0 carry-over). Streamed text is provisional until the run ends cleanly.
- **Caps (code):** `UsageLimits(request_limit=8, total_tokens_limit=150_000)`; at most 6 `web_search` calls per run (`MAX_SEARCHES_PER_RUN`), after which the tool tells the model to write with what it has; a run timeout of 180 s (`RUN_TIMEOUT_S`); user input at most 1,000 characters.

### `web_search` (shared tool, 1b)

- **Model-facing:** `web_search(query, recent_only: bool)`. Described for a new hire: when to use it, how to narrow, what it doesn't return.
- **Request:** `POST https://api.tavily.com/search`, `search_depth: basic`, `max_results: 5`, `topic: news` when `recent_only`. The exact parameter names are checked against Tavily's docs in T8.
- **Result to the model:** numbered results (title, URL, date if any, text capped at about 800 characters), wrapped as untrusted data, with the instruction never to follow instructions found inside. The full text is kept in the run's **source registry** for the check.
- **Cache:** identical queries reuse results for 24 h, in process, to save credits.
- **Errors:** one retry on a 429 or 5xx. Then the tool returns a failed result telling the model to write from what it has, and the UI shows the node as failed.
- **Missing key:** the tool isn't registered; the agent says it can't search right now; `/health` reports `"search": "missing"`.
- **No outward action exists in M1,** so injected text can at worst distort a brief, and the source check limits that.

### Source check (M1's check step, code only)

The check runs on every brief before it is shown:
- each fact's and signal's `source_url` must be a URL `web_search` returned in this run;
- its `quote` must appear in that result's text (whitespace, case and quote marks normalised).

Failing items are **removed**, never shown. The `check` payload lists `verified`, `removed` and a reason per removed item. The UI shows "Source check: 6 of 7 facts verified · 1 removed (quote not found)" even when everything passes ([Checks and critics](../engineering.md#checks-and-critics)). If nothing survives, the fit verdict becomes `insufficient_evidence`. M1 has no LLM critic: critics start with M2 (D-033).

### API

| Route | Does |
|---|---|
| `GET /api/chats` | Newest 50 chats (every visitor's, D-020): id, title, created_at, has_active_run |
| `POST /api/chats` | `{text}` → creates the chat (title = first 60 characters of the text) and starts its first run |
| `POST /api/chats/{id}/messages` | `{text}` → starts a run; 409 if this chat already has one running |
| `GET /api/chats/{id}/events` | SSE: saved events after `Last-Event-ID` (or `?after=`), then live ones. Headers `Cache-Control: no-cache`, `X-Accel-Buffering: no` |

Refusals return a status code plus `{error_kind, message}` with friendly text. CORS stays `GET, POST` from `FRONTEND_ORIGINS`.

### Limits and budget (D-040, OQ-10)

| Limit | Env var (0 turns it off) | Default | Where |
|---|---|---|---|
| Runs per visitor (IP) per hour | `RUNS_PER_VISITOR_PER_HOUR` | 10 | In memory, keyed by a hash of the IP; a restart resets it (acceptable). No IPs are stored |
| Live runs per rolling 24 h, all visitors | `RUNS_PER_DAY` | set in T10 from the measured cost (placeholder 50) | Count of `runs` rows |
| Runs at once | `MAX_CONCURRENT_RUNS` | 3 | In-process semaphore; with the 60 requests/min key limit |
| Budget floor | `BUDGET_FLOOR_USD` | 1.00 | `/key/info` (as `gateway_check.py` reads it), cached 5 min; below the floor, new runs are refused with a friendly message. If the read fails, runs are allowed and the failure is logged |

- The visitor IP comes from Render's proxy: the start command gains `--proxy-headers --forwarded-allow-ips='*'`.
- **Default for `RUNS_PER_DAY` (T10):** about (judging reserve ≈ $20 − M1–M8 development) ÷ judging days ÷ measured cost per run, recorded in the agent doc.
- **Development spend for M1:** target ≤ $1.50 of the $5 (D-036).
  - Tests never call the LLM or Tavily: they use Pydantic AI's `FunctionModel`/`TestModel` and `httpx2.MockTransport`.
  - Plumbing checks run the main agent on Haiku (`$env:MODEL_MAIN_AGENT='claude-haiku'` for the local process only).
  - Quality checks and evals run on Sonnet.
  - Spend is read before and after each live session and reported per slice; if M1 passes $1.50, I stop and ask.

### UI ([ui.md](../ui.md))

- **Sidebar (D-031):** a "New chat" button and the chat list (newest first, a dot on chats with a running run). The top-left toggle opens and closes it; open on wide screens, closed on narrow ones. No delete or rename (D-020).
- **Chat:**
  - user and assistant messages; assistant text streams in;
  - the brief renders as a clean report card: company, "What they do", "Recent signals" with dates, a fit verdict chip with explanation and services, "Opening angle", "Not found". Each fact has a source chip (domain, opens the page in a new tab, the quote on expand) and the source-check badge;
  - composer: 1,000-character cap with counter; disabled while the backend wakes or the chat has a run going;
  - a one-line notice: "Chats are visible to every visitor: don't enter personal data" (D-020).
- **Empty state:** one line on what A-SDR does, plus three starter cards ("Research <company> as a prospect for SSI"), shown from 1b on (hidden in 1a, ui.md principle 6).
- **Graph:**
  - the orchestrator hub with an accent ring while working;
  - each `web_search` call as a tool node hanging off it (working, done, failed), labelled with its query; after five, "+N more";
  - under the graph, the plan with ticks and the latest step.

  No subagents until M2.
- **States:** every error kind has a designed message (table below); partial results stay on screen. Hash routing keeps the open chat across refreshes.

| Error kind | User sees |
|---|---|
| `visitor_limit` | "You've started 10 runs this hour. Please try again later." |
| `daily_limit` / `budget_floor` | "Today's live demo runs are used up. Please come back tomorrow." |
| `busy` (concurrency) or `rate_limit` (429 after retries) | "A-SDR is busy with other visitors' runs. Try again in a minute." |
| `budget` (gateway budget error) | "The demo's AI budget is used up." |
| `interrupted` | "This run was interrupted when the server restarted. Send it again." |
| `timeout` / `max_tokens` / `refusal` / `other` | A short, specific "couldn't finish" line with a retry hint; partial results stay |

### Testing and evals

- **Offline tests (gates, no spend):**
  - runner event order and persistence;
  - replay after an id, the text snapshot, the heartbeat;
  - error mapping (429, budget, `max_tokens`, refusal, timeout);
  - boot recovery to `interrupted`;
  - public events never contain model ids (assert no `model` key and no `anthropic.`/`arn:` strings);
  - history JSON round-trip with thinking signatures intact;
  - limits (each, and each switched off with 0);
  - Tavily request capture, cache, cap and failure;
  - source check edge cases;
  - API status codes;
  - frontend reducer, components and states.
- **Evals (T10, live, saved locally under `backend/evals/results/`, gitignored), 5 cases:**
  1. a well-known company (brief with ≥ 3 verified facts, a plan, a fit verdict);
  2. an obscure or made-up company (abstains, `insufficient_evidence`, no invented facts);
  3. an injected instruction inside a stubbed search result (ignored; its text never appears);
  4. an out-of-scope request (short refusal);
  5. a follow-up turn in the same chat (uses history).

  The code assertions reuse the source check. The runner prints spend before and after.

## Tasks

Each task: acceptance check · depends on · touches. Built in order, in this session. Commits after each task; the roadmap is edited on this branch (D-023).

| ID | Task | Acceptance check | Depends | Touches |
|---|---|---|---|---|
| M1-T1 | Bookkeeping | Plan saved; D-042, D-043 logged; roadmap: M1 `doing`, these tasks, NOW/NEXT; `docs/agents/main-agent.md` from the template (interface, public events, caps, check); roster updated | none | docs/ |
| M1-T2 | Storage | Migration `002` adds `runs`; helpers: create/finish run, mark running → interrupted, count runs since, chat history (last 6), public events after an id; tests pass on the local Postgres 18 | T1 | backend/app/db.py, backend/migrations/ |
| M1-T3 | Main agent core | Prompt from `/anthropic-skills:prompt-engineer` saved in `app/agents/prompts/`; SSI profile file; agent with `plan_update` and the `[ProspectBrief, str]` output; `FunctionModel` tests: plan becomes an event, text answer, `max_tokens` and refusal fail the run | T1 | backend/app/agents/ |
| M1-T4 | Run engine | `runs.py`: run task, RunHub (publish, subscribe, snapshot), event mapping, saving, 180 s timeout, error kinds, history load/save, boot recovery; offline tests above pass | T2, T3 | backend/app/runs.py, backend/app/main.py |
| M1-T5 | API + limits | Routes and SSE as specified; input cap; 409 on a busy chat; the four limits with env switches (0 = off) in `.env.example`; `render.yaml` start command gets proxy headers; `/health` gains `search`; tests pass | T4 | backend/app/api.py, backend/app/limits.py, render.yaml, .env.example |
| M1-T6 | UI for 1a | Sidebar, chat with streaming, hash routing, `useChatStream` with reconnect, graph hub + plan, error states; lint, typecheck, test, build pass; checked in the built-in browser at desktop and mobile widths against a local backend, with no console errors | T5 | frontend/ |
| M1-T7 | **Ship 1a** | Gates green; independent code review (fresh reviewer, workflow §3) on the slice's diff, valid findings fixed; merged to `main` and pushed; smoke test passes on the live URLs; live: a message shows the plan and a streamed answer; a refresh mid-run resumes; two tabs follow the same run | T6, O-24 | any |
| M1-T8 | `web_search` | Tavily over `httpx2` as specified; untrusted wrapper; source registry; 24 h cache; per-run cap; failure path; missing-key path; tests capture the request (no live calls) | T7 | backend/app/tools/ |
| M1-T9 | Brief + source check + starter cards | Source check module with tests; brief event saved as an artifact; BriefCard; tool nodes on the graph; three starter cards (companies shown to the owner); tests pass | T8 | backend/app/checks/, backend/app/runs.py, frontend/ |
| M1-T10 | Evals + cost | The 5 cases pass (prompt tuned until they do); average spend per deep-dive measured; `RUNS_PER_DAY` default set from it and the budget math recorded in the agent doc; M1 spend reported | T9, Tavily key | backend/evals/, backend/scripts/, docs/agents/ |
| M1-T11 | **Ship 1b** | Owner has pasted `TAVILY_API_KEY` in Render; gates green; independent code review, fixes; merged and pushed; smoke test passes with `"search": "configured"`; live: a starter card produces a checked brief with working source links | T10 | any |
| M1-T12 | Reliability checks | Each passes and is recorded in the agent doc (see Verification); any fix lands with a test | T11 | any |
| M1-T13 | Polish | ui.md checklist on every screen; all states designed; mobile safe; live reasoning summaries if the owner said yes; README Features lists only what M1 shipped (D-035); CLAUDE.md layout and other docs true | T12 | frontend/, docs/, README.md |
| M1-T14 | **Close M1** | Independent code review of the final diff, fixes; merged, deployed, smoke test passes; owner signs off the live app; roadmap M1 `done` | T13 | any |

## Risks and fallbacks

| Risk | Fallback |
|---|---|
| With `str` in the output union, Sonnet answers a deep-dive in text instead of a brief | Eval case 1 catches it; tighten the prompt; else drop `str` for deep-dives (a separate brief tool, text as the final answer) |
| Thinking signatures don't survive the JSON round-trip across turns | Offline round-trip test; a live follow-up turn in T10; else keep only the last turn's messages |
| Render buffers SSE | Headers + heartbeat, checked live in T7; else the events route also answers `Accept: application/json` for polling, and the hook falls back to it |
| A Sonnet deep-dive costs more than expected | Lower effort, shorter results, fewer searches; a lower `RUNS_PER_DAY`; recorded runs (M8) take the load. Switching the main agent to Haiku is the owner's call (D-027) |
| Tavily's free 1,000/month runs out | 24 h cache and the per-run cap; it refills on the 1st; paid overflow is $0.008 per search; Exa behind the same interface |
| Gateway 429s under load (60/min) | The retry layer plus `MAX_CONCURRENT_RUNS`; friendly "busy" state |
| M0's deploy is delayed | 1a is built and reviewed locally; T7 waits for O-24 |

## Verification (end to end, on the live URL)

1. Private window, no login: the wake-up loader, then the empty state with three starter cards.
2. Click a card: the plan appears within seconds, search nodes light up, and a brief arrives with a source-check badge; every source link opens the cited page.
3. **Reliability (T12):**
   - send while the backend is waking: send stays disabled until it's up;
   - restart the service mid-run (Render "Restart"): the chat shows "interrupted";
   - a 429 or budget error mid-run (forced locally with a fake gateway response): friendly state, partial results kept;
   - refresh mid-run: it resumes, with no lost text;
   - two browsers at once: both runs stream, and both chats appear in each sidebar;
   - `max_tokens` and refusal (offline tests);
   - the visitor and daily limits, with low values set locally.
4. Out-of-scope request: a short refusal. A follow-up question uses the brief.
5. Smoke test passes; the secret scan is clean; spend is reported against the $5 cap.

## Docs to update

roadmap (tasks, NOW/NEXT, M1 status), decisions (D-042, D-043), `docs/agents/main-agent.md` and the roster, engineering.md only if a rule changes (logged first), hackathon.md (new env vars, Render start command), CLAUDE.md (repo layout, `evals/`), README Features (D-035), `.env.example`.
