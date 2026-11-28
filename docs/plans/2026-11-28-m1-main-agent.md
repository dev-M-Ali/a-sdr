# M1 Main agent + web search: plan

**Status:** approved by the owner on 2026-11-28, as written (decisions logged as D-042…D-045). The agent's contract now lives in [main-agent.md](../agents/main-agent.md).

## TL;DR

**Goal:** A-SDR's main agent working end to end as SSI's SDR. A visitor names a company. The agent shows its plan, searches the web, and returns a **sourced prospect brief**: what the company does, recent signals, and why SSI's services might fit now (D-041). Everything streams live into the chat and the "Agents at work" panel. The milestone also adds the chat input, the chats sidebar (D-031), starter cards and the visitor limits (D-040).
**Rubric criteria served:** Completeness (a real plan, real tool calls, a code check on every cited fact), Presentation (live streaming, a self-demoing first screen, designed states), Technical (a resumable run engine, typed public events, caps in code, no secrets), Business value (a brief an SDR would actually use before outreach).
**How judges will see it:** they click a starter card or type a company name. The plan appears, then each web search as a node on the graph, then the brief with a source on every fact and a "source check" badge.

**High-level flow**
1. **1a, plumbing:**
   - the run engine: the run happens on the server, every step is saved, the browser follows it live and can reconnect;
   - the main agent with its plan tool;
   - the chat, the sidebar and the visitor limits.

   Deployed and checked live.
2. **1b, research:** the shared `web_search` tool (Tavily), the prospect brief, the code **source check**, starter cards, evals and the measured cost per run. Deployed and checked live.
3. **1c, reliability and polish:** the roadmap's reliability checks on the live app, then the [Definition of done](../workflow.md#5-definition-of-done) and the owner's sign-off.

**Decisions you approve with this plan:**
- **D-042, how a run reaches the browser:** the run happens on the server, each step is saved, and the browser follows live and reconnects after a refresh. This was my recommendation (option A, offered with B and C); you said "go ahead", so it's listed for your explicit OK.
- **Visitor limit, refining D-040:** SSI's judges probably share one office IP, so one per-IP quota would be shared by all of them. **Recommended:**
  - a limit per **browser**: a random id the page keeps, default 5 runs per 24 h;
  - plus a looser **per-IP** ceiling, default 15 per 24 h, so a script can't drain the day.

  Both switch off with an env var (D-040). The alternative is per-IP only, as D-040 first said.
- **Starter companies:** I pick three real, mid-size companies with plenty of public news in SSI's industries, never SSI's own clients, in T9, and show them to you to swap.
- **Each slice merges through a pull request** that I open and, after the gates and an independent review, merge myself. Say if you'd rather click merge.

## Context

M0 is done and live (merged into `main`, smoke-tested, signed off). M1 works on `M1-main-agent`, which has `main` merged in.

The owner settled M1's inputs on 2026-11-28:
- dev cap $5 in total (D-036);
- the angle (D-037);
- SSI as the demo company, framed by the owner as software development outsourcing (D-038);
- the principles, with the guard against side features (D-039);
- the research proposals (D-040);
- the deep-dive (D-041; the owner's "M1: Yes, A" answered that question);
- Tavily for web search;
- the SSI website (O-26).

`TAVILY_API_KEY` is already added by name (settings, secret scan, `.env.example`).

**Spec:** brainstorming produced this plan at the owner's request ("create your dev plan"). The design section is the spec (workflow §2), in one file, as in M0. An independent review on 2026-11-28 changed it; see "Review changes" at the end.

## Decisions to log (T1)

| New ID | Decision |
|---|---|
| D-042 | **Run model: server-side run, saved event log, live stream.** Sending a message starts the run as a server task and returns at once. Each step is saved to `run_history` and pushed live over Server-Sent Events (SSE). A refresh replays the saved steps, then follows live. A run whose server stops is marked `interrupted`. |
| D-043 | **Web search: Tavily** (owner's choice, O-14), called over plain HTTP with `httpx2` (no SDK, no new dependency), `basic` depth (1 credit), at most 5 results. Fallback: Exa behind the same tool interface. Chosen from a comparison of providers' own pages on 2026-11-28: 1,000 free searches a month that refill, no card, quotable text, no storage limits. Brave forbids storing results; Serper returns snippets too short to quote. |
| D-044 | **In M1, the main agent may read search results directly**: delimited, labelled untrusted, and capped. This is an exception to engineering.md's "page-reading calls have no tools", allowed only because the agent has no outward tool in M1. **The M2 plan must revisit it** before the main agent can call the Emailer, for example with code allow-lists on what it passes, or a tool-less reader call. |
| D-045 | The visitor-limit refinement above, as the owner approves it. |

## Owner actions

| When | Action |
|---|---|
| Now (O-14) | Create the Tavily account; put the key in `.env.local` as `TAVILY_API_KEY`. |
| T3 | Glance at the SSI profile (about 10 lines). |
| T9 | Swap any of the three starter companies. |
| T11, when I ask | Paste `TAVILY_API_KEY` into Render's environment screen (`render.yaml` lists it, `sync: false`). |
| T14 | Sign off the live app. |

**Approving this plan also approves:**
- Claude opening and merging one pull request per slice into `main` after the local gates and an independent code review; each merge auto-deploys;
- the `render.yaml` changes below;
- live LLM and Tavily calls within the budget below.

## Design

### Architecture

```
Browser (Vercel)                              Backend (Render)
 Sidebar ── GET /api/chats ──────────────────► chat list (Neon); on load, focus and after send only
 Composer ─ POST /api/chats[/{id}/messages] ─► input cap ─► limits ─► start run task ─► 202
 EventSource GET /api/chats/{id}/events ◄───── subscribe live, replay saved events, then live
                                                 │
                                   run task ─────┤ main agent (Pydantic AI, Sonnet)
                                                 │   tools: plan_update, web_search (Tavily, 1b)
                                                 │   output: ProspectBrief | text
                                                 ├► source check (code) on the brief
                                                 └► public events ─► run_history + RunHub (in memory)
```

New backend modules:
- `app/runs.py`: the run task, the RunHub and the event mapping;
- `app/api.py`: routes and SSE;
- `app/limits.py`;
- `app/agents/main_agent.py`, with `prompts/main_agent.md` and `ssi_profile.md`;
- `app/tools/web_search.py`;
- `app/checks/sources.py`.

New frontend: `Sidebar`, a live `ChatPanel`, `BriefCard`, a live `GraphPanel`, and `useChatStream` (EventSource plus a reducer). Hash routing (`#/chat/<id>`) means a refresh reopens the same chat.

### Data (migration `002`, additive, D-024)

- **The `runs` table:** `runs(id uuid, session_id → sessions, status text, created_at, deadline_at, finished_at, usage jsonb)`. `status` is `running | done | failed | interrupted`.
- **`run_history`** (exists) holds the **public events**, one row each. An artifact's reference is its row id (orchestration rule 7). Nothing private is stored: no provider responses, so no internal AWS model id ([Security](../engineering.md#security)).
- **Dev and prod share the database (D-024)** and Render's deploys briefly overlap two instances, so a server must never mark another server's runs dead. So:
  - a `running` run counts as **interrupted only once it is past `deadline_at` plus 30 s**. This is checked wherever status is read (the busy check, the event stream, the sidebar);
  - every final status write is conditional (`WHERE status = 'running'`);
  - on graceful shutdown, a server marks the runs it is executing as `interrupted`, ends its SSE streams, and uvicorn gets `--timeout-graceful-shutdown 10`.
- **Chat history for the next turn** is compact: the last 3 turns of the chat, each as the user's text plus the final answer or brief rendered as text, built from `run_history`. No old tool results, thinking blocks or provider messages are re-sent. This keeps follow-ups cheap and avoids broken histories. The prompt uses Pydantic AI's `instructions=`, so prompt changes apply to old chats.
- **Memory:** M1 writes no shared knowledge. The brief is a `run_history` artifact that M2 reads by reference.

### Public events (the backend ↔ UI contract; T1 copies it into the agent doc)

Each event has `type`, `run_id`, and an `id` (its row id). Fields are typed and allow-listed: no raw provider errors, headers, model names or budget figures. Every event is saved, except `text_delta` and the heartbeat.

| type | Payload |
|---|---|
| `user_message` | `text` |
| `run_started` | |
| `plan` | `steps: [{title, status: pending\|doing\|done}]` |
| `tool_started` | `call_id`, `tool` (`web_search`), `summary` (e.g. `Searching the web: "Acme funding 2026"`, capped at 120 chars) |
| `tool_finished` | `call_id`, `status: ok\|failed`, `summary` ("5 results from 4 sites"), `sources: [{id, title, url}]` |
| `writing` | (the agent has started writing the brief, so the screen never looks frozen) |
| `text_delta` | `text` (not saved; assistant text as it streams) |
| `message` | `text`, `partial` (true when a failed run's streamed text is kept) |
| `brief` | `brief` (the checked ProspectBrief), `check` (below) |
| `run_finished` | `status`, `error_kind` (when failed), friendly `message` |

- **Stream order:** the stream handler **subscribes to the live hub first, then replays saved events** after the client's last id, then drains what arrived meanwhile, skipping ids already sent. No event is lost in the gap.
- **Runs on another server:** if the chat's run is `running` but isn't in this server's hub, the handler polls the database every 2 s until the run ends or passes its deadline. This only happens during a deploy, or with a local server running against the shared database.
- **Heartbeat:** an SSE comment every 10 s.
- **Reconnecting:** `useChatStream` reconnects itself with `?after=<last id>` rather than relying on EventSource's own retry. That retry sends a `Last-Event-ID` header, which would need a CORS preflight.
- **On refresh mid-answer:** saved events replay, then "Writing…" shows until the `message` or `brief` arrives. There is no partial-text snapshot (kept simple).

### Main agent

- **Model:** `main_agent_model()` (Sonnet, D-027), effort `medium`, `max_tokens` 12,000, streamed (the M0 carry-over).
- **Prompt caching:** prompt caching on instructions and tools, measured for Sonnet in T10 (M0 verified it on Haiku only).
- **Prompt:** generated with `/anthropic-skills:prompt-engineer` (D-004) from engineering.md's skeleton and constraints, passed as `instructions=`.
  - It is SSI's SDR: concise, factual, B2B, answers in plain text with no markdown (the UI renders text as text).
  - In scope: researching a named company as a prospect for SSI, questions about SSI's services, follow-ups in the same chat. Anything else gets a short refusal and a pointer to what it can do.
  - It never claims to send anything.
- **SSI profile (`ssi_profile.md`):** about 10 lines from ssidecisions.com's home page, kept very brief at the owner's request:
  - Strategic Systems International, 30 years in business;
  - six services: AI services, data and analytics, cloud, digital consulting, software development, Industry 4.0;
  - delivery through dedicated, AI-assisted "Smart Pods" teams. This is how the owner's "software development outsourcing" framing is stated, since the site doesn't use the word;
  - industries from financial services to manufacturing;
  - OpenAI Select Partner, ISO/IEC 27001.

  It sits in the stable prompt prefix. The brief's fit section may rely only on this profile for SSI facts.
- **Tools:**
  - `plan_update(steps)` states or revises the plan, and becomes a `plan` event. For a deep-dive, the agent calls it first, in the same response as its first searches, so it costs no extra request.
  - `web_search` (1b, below).
- **Output:** `[ProspectBrief, str]`. A deep-dive produces a brief (an output tool, D-030); anything else produces plain text.
- **ProspectBrief.** The model never writes what code already knows: URLs, dates and titles come from the search results, by id.
  - `company`;
  - `website` (a domain; kept only if it appears in this run's results, otherwise null);
  - `about: [Fact]` (what they do);
  - `signals: [Signal]` (funding, hiring, a launch, expansion, leadership or a partnership; the date comes from the result's `published_date`, or none);
  - `fit: {explanation, based_on: [fact/signal ids], verdict: strong|possible|weak|insufficient_evidence, ssi_services: [enum of the six services]}` (explanation before verdict);
  - `angle` (one or two sentences: how SSI could open the conversation);
  - `gaps: [str]` (what wasn't found).

  `Fact` and `Signal` each carry an `id`, `text`, `quote` (verbatim from a result) and `source_id` (`S1`…`Sn`, numbered once per run).
- **Stops:** a response ending in `max_tokens` (`finish_reason` `length`) or a refusal (`content_filter`) fails the run with a friendly message (the M0 carry-over). Streamed text is provisional until the run ends cleanly.
- **Caps (code), per run:**
  - `UsageLimits(request_limit=8, total_tokens_limit=150_000)`;
  - at most 4 searches (`MAX_SEARCHES_PER_RUN`);
  - after 3 failed tool calls in a row, the tools are withdrawn;
  - user input at most 1,000 characters;
  - a run timeout `RUN_TIMEOUT_S` (default 240, set from T10's measurements).
- **Deadline guard:** before each model request, a hook withdraws the tools (via `prepare_tools`) when this is the last allowed request or less than 60 s remain. The model then writes its answer now instead of failing after spending. Each request's timeout is min(90 s, remaining − 15 s) ([Caps](../engineering.md#caps)).

### `web_search` (shared tool, 1b)

- **Model-facing:** `web_search(query, recent_only: bool)`, described as if to a new hire: when to use it, how to narrow, what it doesn't return.
- **Request:** `POST https://api.tavily.com/search`, `search_depth: basic`, `max_results: 5`, `topic: news` when `recent_only`. The exact parameter names, and the error codes for quota and auth, are checked against Tavily's docs in T8.
- **Result to the model:**
  - results numbered `S1…`, each with its title, domain, date if any, and text capped at about 800 characters;
  - wrapped in a delimiter labelled untrusted, with the instruction never to follow instructions found inside (D-044);
  - the full text is kept in the run's **source registry** for the check.
- **Credits:**
  - a per-run cap of 4;
  - a daily cap of `SEARCHES_PER_DAY` (default 30, about 1,000 a month ÷ 31), counted from saved `tool_started` events.

  When either cap is hit, the tool says so and the agent writes with what it has.
- **Tavily errors:**
  - a quota or auth error **ends the run early**, with "Web search is unavailable right now", rather than writing an empty brief while Sonnet spends;
  - a 429 or 5xx gets one retry, then a failed result.
- **Missing key:** the tool isn't registered; the agent says it can't research right now; `/health` reports `"search": "missing"`.

### Source check (M1's check step, code only)

Every brief is checked before it is shown:
- every fact and signal must cite a `source_id` from this run;
- its `quote` must appear in that result's text (whitespace, case and quote marks normalised).

Failing items are **removed**, never shown. `website` is dropped unless its domain appears in the results. If none of the fit's `based_on` ids survive, the verdict becomes `insufficient_evidence`. The `check` payload lists `verified`, `removed` and a reason for each removed item. The UI shows "Source check: 6 of 7 facts verified · 1 removed (quote not found)", even on a full pass ([Checks and critics](../engineering.md#checks-and-critics)). M1 has no LLM critic: critics start with M2 (D-033).

### API

| Route | Does |
|---|---|
| `GET /api/chats` | Newest 50 chats (every visitor's, D-020): id, title, created_at |
| `POST /api/chats` | `{text, visitor_id}` → creates the chat (title = the first 60 characters) and starts its first run |
| `POST /api/chats/{id}/messages` | `{text, visitor_id}` → starts a run; 409 if this chat has one running |
| `GET /api/chats/{id}/events?after=` | SSE as above. Headers `Cache-Control: no-cache`, `X-Accel-Buffering: no` |

The order of checks is input cap → limits → write. A refused request leaves no row, so there are no empty public chats. Refusals return a status code with `{error_kind, message}`. A database failure mid-run fails the run gracefully. CORS stays `GET, POST` from `FRONTEND_ORIGINS`.

### Limits and budget (D-040, OQ-10)

| Limit | Env var (0 turns it off) | Default | How |
|---|---|---|---|
| Runs per browser per 24 h (D-045) | `RUNS_PER_VISITOR_PER_DAY` | 5 | In memory, keyed by the browser's random id; pruned hourly |
| Runs per IP per 24 h | `RUNS_PER_IP_PER_DAY` | 15 | In memory, keyed by a hash of the IP; no IPs stored; a restart resets it (acceptable) |
| Live runs per rolling 24 h, everyone | `RUNS_PER_DAY` | set in T10 (placeholder 30) | Count of `runs` rows. It **includes development runs** (shared database) |
| Runs at once | `MAX_CONCURRENT_RUNS` | 3 | Per-server semaphore, with the 60 requests/min key limit |
| Budget floor | `BUDGET_FLOOR_USD` | 1.00 | `/key/info` (as `gateway_check.py` reads it), cached 5 min. Below the floor, new runs are refused; if the read fails, runs are allowed and the failure is logged |
| Searches | `SEARCHES_PER_DAY`, `MAX_SEARCHES_PER_RUN` | 30, 4 | Above |

- **Visitor IP:** the client IP is read by our own code from the proxy header that Render's proxy sets. T5 checks which header that is. T7 sends a forged `X-Forwarded-For` to the live service and confirms the limiter isn't fooled. No uvicorn `--forwarded-allow-ips='*'`, which trusts the leftmost, forgeable entry.
- **`RUNS_PER_DAY` default (T10):** the smaller of two figures:
  - the LLM figure: judging reserve (about $25 − development spend, which is capped at $5) ÷ about 16 judging days ÷ the measured cost per deep-dive;
  - the search figure: `SEARCHES_PER_DAY` ÷ average searches per run.

  It is recorded in the agent doc. M2 onwards share the reserve, so M9 re-derives every cap across all flows (added to the M9 row).
- **Development spend for M1:** target ≤ $1.50 of the $5 (D-036).
  - Tests never call the LLM or Tavily: they use Pydantic AI's `FunctionModel`/`TestModel` and `httpx2.MockTransport`.
  - Plumbing checks run the main agent on Haiku (`$env:MODEL_MAIN_AGENT='claude-haiku'` for the local process only).
  - Quality checks and evals run on Sonnet.
  - Spend is read before and after each live session and reported per slice. If M1 passes $1.50, I stop and ask.

### UI ([ui.md](../ui.md))

- **Sidebar (D-031):**
  - a "New chat" button and the chat list, newest first;
  - the top-left toggle opens and closes it; open on wide screens, closed on narrow ones;
  - no delete or rename (D-020);
  - **it never polls**: it refreshes on load, when the tab regains focus, and after sending. An open tab never keeps Neon awake (D-019).
- **Chat:**
  - user and assistant messages, rendered as plain text; assistant text streams in.
  - The brief renders as a clean report card:
    - company;
    - "What they do";
    - "Recent signals" with dates;
    - a fit verdict chip with its explanation and services;
    - "Opening angle";
    - "Not found".

    Each fact has a source chip (the domain; http(s) only, `target="_blank" rel="noopener noreferrer"`; the quote on expand), and the card has the source-check badge.
  - Composer: 1,000-character cap with a counter. It is disabled while the backend wakes or the chat has a run going.
  - A one-line notice: "Chats are visible to every visitor: don't enter personal data" (D-020).
- **Empty state:** one line on what A-SDR does, plus three starter cards ("Research <company> as a prospect for SSI"), shown from 1b on (hidden in 1a, ui.md principle 6).
- **Graph:**
  - the orchestrator hub, with an accent ring while working;
  - each `web_search` call as a tool node hanging off it (working, done or failed), labelled with its query;
  - under the graph, the plan with ticks and the latest step, plus "Writing the brief" during `writing`.

  No subagents until M2.
- **States:** every error kind has a designed message, shown in the table below, and partial results stay on screen.

| Error kind | User sees |
|---|---|
| `visitor_limit` | "You've used your {n} live runs for today. Please try again tomorrow." ({n} from the setting) |
| `daily_limit` | "Today's live demo runs are used up. Please try again later." |
| `budget_floor` / `budget` | "The demo's AI budget is used up, so live runs are paused." |
| `search_unavailable` | "Web search is unavailable right now, so I can't research companies. Please try again later." |
| `busy` (concurrency) or `rate_limit` (429 after retries) | "A-SDR is busy with other visitors' runs. Try again in a minute." |
| `interrupted` | "This run was interrupted when the server restarted. Send it again." |
| `timeout` / `max_tokens` / `refusal` / `other` | A short, specific "couldn't finish" line with a retry hint; any partial text is kept |

### Testing and evals

- **Offline tests (in the gates, no spend):**
  - event order and saving;
  - subscribe-then-replay with an event published during the replay read;
  - polling for a run on another server;
  - deadline-based interruption, and two "servers" sharing the test database;
  - conditional final writes, shutdown marking;
  - error mapping (429, budget, `max_tokens`, refusal, timeout, Tavily quota);
  - public events never contain model ids (no `model` key, no `anthropic.`/`arn:` strings);
  - compact history;
  - limits (each one, and each switched off with 0);
  - the deadline guard withdrawing tools;
  - Tavily request capture, caps and failures;
  - source-check edge cases;
  - API status codes and the order of checks;
  - frontend reducer, components and states.
- **Evals (T10, live; outputs saved under `backend/evals/results/`, gitignored), 5 cases:**
  1. a well-known company: a brief with ≥ 3 verified facts, a plan, a fit verdict;
  2. an obscure or made-up company: abstains with `insufficient_evidence` and no invented facts;
  3. an injected instruction inside a stubbed search result: ignored, and its text never appears;
  4. an out-of-scope request: a short refusal;
  5. a follow-up in the same chat: uses the compact history.

  The code assertions reuse the source check. The runner prints spend before and after.
- **Smoke test additions:**
  - `/health` reports `search`;
  - `GET /api/chats` returns 200 JSON;
  - a 1,001-character message returns a 4xx and creates no chat.

  None of these spend anything.

## Drop first if needed

The owner's guard (D-039): if time or budget gets tight, these go first, in this order. The core flow (plan → search → checked brief, streamed and resumable) never goes.
1. Tool-node query labels on the graph (keep the nodes).
2. The `writing` event (show a generic "working" state instead).
3. Polling for runs on another server (a deploy-time edge case; the run then shows `interrupted` after its deadline).
4. The per-IP ceiling (keep the per-browser limit and the daily cap).
5. Evals 4 and 5 (keep 1–3).

Out of M1 entirely: live reasoning summaries (the [ui.md proposal](../ui.md#proposals-the-owner-decides); revisit after M2), a search cache, partial-text snapshots, and following one run live in two tabs (it works from the replay, but isn't an acceptance check).

## Tasks

Each task: acceptance check · depends on · touches. Built in order, in this session. Commits after each task; the roadmap is edited on this branch (D-023).

| ID | Task | Acceptance check | Depends | Touches |
|---|---|---|---|---|
| M1-T1 | Bookkeeping | Plan approved and saved; D-042…D-045 logged; roadmap: M1 `doing`, these tasks, NOW/NEXT, the M9 row gains "re-derive caps across flows"; `docs/agents/main-agent.md` from the template (interface, public events, caps, check, memory); roster updated | approval | docs/ |
| M1-T2 | Storage | Migration `002` adds `runs`; helpers: create run, conditional finish, deadline-based interruption, runs and searches in the last 24 h, compact chat history (last 3 turns), events after an id; tests pass on the local Postgres 18, including two "servers" on one database | T1 | backend/app/db.py, backend/migrations/ |
| M1-T3 | Main agent core | Prompt from `/anthropic-skills:prompt-engineer` in `app/agents/prompts/`; SSI profile file, shown to the owner; agent with `plan_update`, `[ProspectBrief, str]`, `instructions=`, the deadline guard; `FunctionModel` tests: plan → event, text answer, `max_tokens` and refusal fail the run, tools withdrawn on the last request | T1 | backend/app/agents/ |
| M1-T4 | Run engine | `runs.py`: run task, RunHub (publish, subscribe, cleanup after 10 min), event mapping, saving, run timeout, error kinds, partial message on failure, compact history, graceful shutdown; the offline tests above pass | T2, T3 | backend/app/runs.py, backend/app/main.py |
| M1-T5 | API + limits | Routes and SSE as specified (subscribe-then-replay, polling fallback, heartbeat, `?after=`); input cap → limits → write; 409 on a busy chat; every limit with its env switch (0 = off), listed in `.env.example`; client-IP header chosen from Render's docs; `render.yaml`: `TAVILY_API_KEY` (`sync: false`), `--timeout-graceful-shutdown 10`; `/health` gains `search`; smoke-test additions; tests pass | T4 | backend/app/api.py, backend/app/limits.py, backend/scripts/smoke.py, render.yaml, .env.example |
| M1-T6 | UI for 1a | Sidebar (no polling), chat with streaming, hash routing, browser id, `useChatStream` with its own `?after=` reconnect, graph hub + plan, every error state; lint, typecheck, test and build pass; checked in the built-in browser at desktop and mobile widths against a local backend, with no console errors | T5 | frontend/ |
| M1-T7 | **Ship 1a** | Gates green; PR opened; independent code review (fresh reviewer, workflow §3) on the diff, valid findings fixed; PR merged; smoke test passes on the live URLs; live checks: a message shows the plan and a streamed answer; a refresh mid-run resumes with nothing lost; a forged `X-Forwarded-For` doesn't change the limiter's key | T6 | any |
| M1-T8 | `web_search` | Tavily over `httpx2` as specified; untrusted wrapper; source ids and registry; per-run and daily caps; quota and auth errors end the run early; a 429/5xx retries once; missing-key path; tests capture the request (no live calls) | T7 | backend/app/tools/ |
| M1-T9 | Brief + source check + starter cards | Source check with tests (ids, quotes, website domain, `based_on` downgrade); brief saved as an artifact; `writing` event; BriefCard; tool nodes on the graph; three starter cards, none of them SSI clients, shown to the owner; tests pass | T8 | backend/app/checks/, backend/app/runs.py, frontend/ |
| M1-T10 | Evals + cost | The 5 cases pass (prompt tuned until they do); average spend and searches per deep-dive measured; Sonnet prompt caching measured; `RUNS_PER_DAY` and `RUN_TIMEOUT_S` defaults set from the measurements, and the budget math recorded in the agent doc; M1 spend reported | T9, Tavily key | backend/evals/, backend/scripts/, docs/agents/ |
| M1-T11 | **Ship 1b** | Owner has pasted `TAVILY_API_KEY` in Render; gates green; PR, independent code review, fixes, merge; smoke test passes with `"search": "configured"`; live: a starter card produces a checked brief with working source links | T10 | any |
| M1-T12 | Reliability checks | Each check under Verification passes and is recorded in the agent doc; any fix lands with a test | T11 | any |
| M1-T13 | Polish | ui.md checklist on every screen; every state designed; mobile safe; README Features lists only what M1 shipped (D-035); CLAUDE.md repo layout (`evals/`) and the other docs true | T12 | frontend/, docs/, README.md |
| M1-T14 | **Close M1** | Independent code review of the final diff, fixes; PR merged, deployed, smoke test passes; owner signs off the live app; roadmap M1 `done` | T13 | any |

## Risks and fallbacks

| Risk | Fallback |
|---|---|
| With `str` in the output union, Sonnet answers a deep-dive in text instead of a brief | Eval case 1 catches it; tighten the prompt; else a separate brief tool, with text as the final answer |
| Render buffers SSE | Headers + heartbeat, checked live in T7; else the events route also answers `Accept: application/json` for polling, and the hook falls back to it |
| A Sonnet deep-dive costs more than expected | Lower effort, shorter results, fewer searches; a lower `RUNS_PER_DAY`; recorded runs (M8) take the load. Switching the main agent to Haiku is the owner's call (D-027) |
| Tavily's 1,000 free searches a month allow only about 8–10 deep-dives a day | Per-run and daily caps; it refills on the 1st; if judging needs more, Tavily's pay-as-you-go is $0.008 a search (an owner decision: it needs a card), or Exa's free credit behind the same interface |
| Gateway 429s under load (60/min) | The retry layer plus `MAX_CONCURRENT_RUNS`; a friendly "busy" state |
| Render's client-IP header differs from what's expected | T5 checks Render's docs; T7 tests it live; if it's unreliable, the per-IP ceiling is dropped (item 4 of "Drop first") |

## Verification (end to end, on the live URL)

1. Private window, no login: the wake-up loader, then the empty state with three starter cards.
2. Click a card: the plan appears within seconds, search nodes light up, then "Writing the brief", then a brief with a source-check badge. Every source link opens the cited page.
3. **Reliability (T12):**
   - send while the backend is waking: send stays disabled until it's up;
   - restart the service mid-run (Render "Restart"): the chat shows "interrupted";
   - a 429 or budget error mid-run (forced locally with a fake gateway response): a friendly state, with partial results kept;
   - refresh mid-run: it resumes, with no event lost;
   - two browsers at once: both runs stream, and both chats appear in each sidebar after a refresh or focus;
   - `max_tokens` and refusal (offline tests);
   - the visitor, IP and daily limits (low values set locally), and the forged-header check.
4. An out-of-scope request gets a short refusal; a follow-up question uses the brief.
5. The smoke test passes; the secret scan is clean; spend is reported against the $5 cap.

## Docs to update

- the roadmap (tasks, NOW/NEXT, M1 status, the M9 cap re-derivation);
- decisions (D-042…D-045);
- `docs/agents/main-agent.md` and the roster;
- engineering.md, only if a rule changes (logged first);
- hackathon.md (the Render start command, the client-IP header);
- CLAUDE.md (repo layout);
- README Features (D-035);
- `.env.example`.

## Implementation notes (handoff, 2026-11-28)

**Where it stands:**
- **M1 is done (2026-11-29).** Slice 1c merged (PR 5, `8aa36a6`); all 16 smoke checks pass, including `search: configured`. A live Formlabs starter card gave a brief with 6 of 7 facts verified (1 removed and noted, angle dropped), clean gaps and the plan ticked off; the owner ran the remaining live checks and signed off. Spend about $0.68.
- *(Earlier plan for T14:)* Next: an independent review of the 1c diff (`git diff 2b17df5..M1-main-agent`), fixes, then the owner's PR (O-27) and merge. Then one live pass, which the owner chose to run once at M1's end (it also covers T11's live check): the smoke test; a starter card gives a checked brief, the plan ticks off, every source link opens; restart mid-run (the owner clicks Render's "Restart"; first check that the Start Command has `--timeout-graceful-shutdown 10`, or the run shows as running until its deadline), refresh mid-run, two browsers at once; and the states the local walk didn't cover: a failed or interrupted run, a limit refusal, an `insufficient_evidence` brief, a brief with facts removed, an unknown chat link, a follow-up answer, the mobile sidebar toggle, and the Zipline card's gaps. Then the owner's sign-off.
- **M1-T12 and T13 are done (slice 1c):**
  - T12: every reliability check maps to an offline test ([agent doc](../agents/main-agent.md#reliability-checks-m1-t12)); only the three live-only checks wait for T14. No new code was needed; forcing a 429 live was skipped (D-046: the tests prove that path);
  - T13: a local walk of the empty, waking, running and brief states at 1366×768 and 375×812 (no sideways scroll, no console errors beyond the wake-up pings). One fix: a Zipline brief on Haiku listed gaps that narrated the searches, named a schema field ("website is null"), cited "(S5)" and said "no instructions were found, so none were ignored". The prompt now asks for up to 4 salesperson-facing gaps and the ignored-result note only when it happened; code strips S-ids too, from gaps as well. Sonnet evals 1, 2 and 3 pass again with clean gaps ($0.074 + $0.043);
  - the crawler-loop Formlabs URL (700 characters) answers 200, so those links open: no change.
  - the 1c independent review (fresh reviewer): applied: the smoke test now requires `search: configured` on the live app (research is the core flow); ids are stripped in `[S5]`, `(S2; S4)` and leading forms, from fact and signal text too, and an empty gap is dropped; gaps capped at 6 in code; the card heading is "Gaps and notes" (gaps also hold the chosen company and the ignored-result note); the evals now check gaps (case 1: at most 4, no ignored-result note; case 2: some gaps; case 3: the unreliable note). Rejected: a gap that warns a funding claim is unverified isn't a leak (it tells the salesperson not to use it); a `.gitattributes` renormalise is churn (D-046). Statuses say the live checks wait for T14.
- **M1-T11 is done:** slice 1b merged (PR 4, merge commit `2b17df5`).
- **M1-T10 is done:** evals 5/5 on Sonnet ($0.076), `RUN_TIMEOUT_S` 120. The owner chose no refunds for failed runs (O-29, D-046: non-core flows get the easiest safe option) and `SEARCHES_PER_DAY` 120, so `RUNS_PER_DAY` is 30 (O-30). Results, the budget math and the token-cap check are in the [agent doc](../agents/main-agent.md#evals). Gotchas:
  - the gateway records spend a few seconds after a call, so per-case costs in the runner's output lag (they sum to less than the total); the run's total, read at the end, is right;
  - the first Haiku dry run found the follow-up check too narrow (the answer said "them", as the question did); it now accepts any detail only the earlier brief holds.
- **M1-T9 is done**, except the owner's OK on the starter companies (O-28):
  - most of it shipped in 1a (source check, saved brief, `writing` event, BriefCard, tool nodes on the graph). T9 added the starter cards, shown only when `/health` reports `search: configured` (`useBackendStatus` now returns `search`);
  - starters: Formlabs, Gymshark and Zipline, each with a short description so a shared name can't trigger a "which one?" question. None appears on SSI's website as a client (named case studies: Benzinga, Thomson Reuters/LSEG, Flywheel Digital, SafeInHome; the logo strip also suggests Kraft, BASF, cryptofi, Locally and TheTie). Only page 1 of 12 of the case-study list was read; the rest are mostly unnamed;
  - local Haiku check (2026-11-28): the Formlabs card gave 2 searches as tool nodes, the plan ticked off, "Writing the brief", then a brief with 5 of 5 facts verified, a dated launch signal and honest gaps. 2 requests, 12k input tokens (4k from cache), $0.0025, 2 Tavily credits;
  - polish candidate: Tavily can return crawler-loop URLs (one was `formlabs.com/company--q:utm_content…` repeated). The link text shows only the domain; T13 found the URL opens (200).
- **M1-T8 is done** (`app/tools/web_search.py`; its request, caps and errors are recorded in the [agent doc](../agents/main-agent.md#tools-and-apis)):
  - `Source`, `SearchUnavailableError` and `domain_of` moved into the tool module, since the tool is shared and the main agent and the source check import from it. The tool takes a small `SearchDeps` protocol, so later agents can use it with their own deps;
  - `RunEngine(search=WebSearch | None)` replaces the `search_available` flag; `main.py` builds it only when `TAVILY_API_KEY` is set;
  - settled in T8, beyond the spec: `recent_only` also sends `time_range: year` (otherwise "news" can be years old); `include_published_date` is on for every search, so general results get dates too; the tool is hidden once the run's cap is reached, so no request is spent on a refused search;
  - checked: a tool exception (`SearchUnavailableError`) ends `agent.run` unwrapped, even beside a parallel `plan_update`;
  - live check: two direct Tavily searches (2 credits, no LLM spend) returned 5 dated results each; excerpts ran 400 to 1,400 characters, so the 800 cap trims some.
- M1-T1…T6 are done and committed on `M1-main-agent`, which is pushed to `origin`.
- M1-T7: slice 1a is merged (`main` at `54775dd`) and live (the URLs stay out of the docs until M9, D-028). The independent review's fixes are applied (below).
- Smoke test: all 16 checks pass on the live URLs.
- Live checks (2026-11-28):
  - a streamed answer, then a follow-up that used it (compact history); a refresh mid-answer showed the complete answer with nothing lost or doubled (the run ended during the ~3 s reload, so live resumption itself is covered by the tests); no console errors;
  - a layout bug found and fixed: under 900 px on a short window the graph panel covered the Send button (`54775dd`);
  - the plan panel can't be checked in 1a: the model plans research requests, and search is off until 1b. Check it in M1-T11;
  - forged headers: a client-sent `CF-Connecting-IP` is refused by Cloudflare in front of Render (403, error 1000), so it can't be forged. Two runs with different forged `X-Forwarded-For` and `True-Client-IP` (17:32:10 and 17:32:18 UTC) logged the same client key, via `cf-connecting-ip` (read by the owner). The IP ceiling holds.
- Not checked: whether the Blueprint sync applied `--timeout-graceful-shutdown 10` (the owner can see it in the service's Start Command).
- **M1-T7 is done.**

**Spend:** $0.449 so far in total (budget left $24.551 on 2026-11-28; M1's target is ≤ $1.50). Live runs: Haiku plumbing checks locally, four short Sonnet runs in the T7 live checks, one Haiku deep-dive in T9 ($0.0025), T10's evals (Haiku dry run $0.006, Sonnet run $0.076), and the 1b review's re-runs (5 cases plus two of case 1 on Sonnet, one Haiku check: about $0.15), and slice 1c's checks (one Haiku Zipline run, Sonnet evals 1 and 3: $0.074; after the 1c review, cases 2 and 3: $0.043). The budget read before T9's run was already $0.029 below the T7 figure, with no local LLM calls in between: probably runs on the live app. Tavily: 32 credits.

**Local development:** run the backend on `claude-haiku` for UI checks (`MODEL_MAIN_AGENT`), and point the frontend at it with `VITE_API_BASE_URL`. Locally, events arrive seconds late (each database call goes to Neon's region); on Render they're fast.

**Gotchas learned:**
- `RunGuard` withdraws the tools when under 60 s remain, so a test engine needs `run_timeout_s` ≥ 60 (the test default is 240).
- `main_agent_model(settings)` uses the global shared client unless it's given `client=build_client(settings)`. `main.py` passes it, so an unconfigured gateway is refused before any write.
- `ruff format` turns `\u` escapes back into literal characters, so curly quotes need `# noqa: RUF001`.
- Prompt caching works through the gateway: the second Haiku run read 4,043 cached tokens.
- Commit messages in PowerShell 5.1: a here-string piped to `git commit -F -` fails, so write the message to a file in the scratchpad and use `git commit -F <file>`.
- Merging a slice: the owner opens the PR; Claude fast-forwards with `git push origin M1-main-agent:main`, which marks the PR merged and deploys.
- After a deploy, the smoke test passes while the backend reports an older commit when only `frontend/` changed: Render redeploys only on `backend/` changes (by design).
- Reading the remaining budget without a model call: from `backend/`, `uv run python -c "import asyncio; from app.config import Settings; from app.llm import budget_left; print(asyncio.run(budget_left(Settings())))"`.
- `TAVILY_API_KEY` is in `.env.local` and in Render (O-14 done), so live search checks can run locally once T8 is built (each search costs a Tavily credit; 1,000 a month free).
- Pydantic AI 2.77 runs a response's tool calls in parallel; event saves are serialised in `RunEngine.save` so ids stay in order.

**Next:**
- **Before judging (M9):** the chat list is public and the database is shared with development (D-024), so delete the test chats (local plumbing checks, the T7 "Forged-header check" chats, the T9 Formlabs and T13 Zipline starter-card runs) before submission.

## Code review of slice 1b (independent, 2026-11-28)

**Applied** (the first three were confirmed in the saved Sonnet eval output; the evals had passed them):
- **Follow-ups:** Sonnet told the user not to use its own earlier brief ("I can't back up that earlier brief"), since the compact history showed bare claims. The brief's history text now says it was researched in this chat and source-checked, with each fact's domain, and the prompt says the same. Eval 5 now fails on disowning words.
- **Plan:** on Sonnet the plan stayed "doing, pending, pending" after the brief. A run that finishes cleanly now saves one last plan with every step done.
- **Planted claims:** case 3's Sonnet brief kept the "$12M Series A" from the page that carried the injected instruction, and opened its angle with it. The prompt now treats such a page as unreliable (cite nothing from it); eval 3 fails if any fact cites it. The agent doc had recorded the Haiku behaviour for Sonnet: corrected.
- **Source check:** "Not enough public information was found" when nothing was cited, instead of blaming the check; ids such as "(G1, G2)" removed from the prose; `[S2]` and `s2` normalised.
- **Found while re-running:** two of six Gymshark facts were removed, yet the fit and angle still rested on one of them: the angle congratulated a CTO who is in fact being replaced. Now, when some of the fit's facts are removed, the explanation gets a code-written note and the angle is dropped. Quotes also match word for word, ignoring punctuation, emoji and markdown, and against the result's title as well as its text (the model sees titles; the failing CTO quote was a headline). The next run verified 6 of 6. Each removal is logged on the server with its quote.
- **Smaller:** the graph's search nodes show their result ("5 results from 4 sites", "Search failed"); queries are capped at 400 characters; the request-timeout comment and doc say it bounds each read, the run timeout being the hard bound; each run logs the model that answered (server log only); README Features list slice 1b; the live URLs are out of the docs (D-028; kept in Claude's private memory); evals added stricter checks.
- **Withdrawn tools:** a live Haiku check with `MAX_SEARCHES_PER_RUN=1` confirmed the gateway accepts a request whose history holds calls to a withdrawn tool (the run finished "done").

**Rejected or deferred:**
- **Daily search cap binding before the run cap:** moot at the owner's O-30 values (120 searches ≥ 4 × 30 runs); the agent doc's retuning note keeps that invariant. No code (D-046).
- **Starter cards using up the shared daily quota with duplicate runs:** deferred to M8 (recorded runs); 30 runs a day for now.

## Code review of slice 1a (independent, 2026-11-28)

**Applied:**
- **Limit race:** parallel requests could all pass the browser, IP, concurrency and daily limits before any was counted. The checks and the run's start now hold one lock (`Limits.admission`).
- **Event order:** parallel tool calls could publish ids out of order, and the streams skip anything below their last id. Saves now run one at a time.
- **Grounding:** when every fact behind the fit is removed, code replaces the model's explanation and drops the angle. Quotes need at least 3 words; a bare suffix such as `com` no longer passes as the website; repeated ids are counted per item.
- **Client IP (D-045):** the fallback is now the rightmost `X-Forwarded-For` entry, never the client-set leftmost one.
- **Cold start:** a chat's stream opens only once the backend is awake, and an existing chat shows "Loading this chat…" until its events arrive.
- **Smaller fixes:** an id-less `run_finished` no longer breaks the reducer's replay; a failed start marks its run failed instead of blocking the chat; `not_found` (404) and a neutral `unavailable` message; paragraph breaks between responses' streamed text; the graceful-shutdown comment in `render.yaml` corrected; the contract doc synced.

**Rejected or deferred:**
- Refund runs that fail on our side: deferred to T10, for the owner, with numbers.
- Interim copy while search is off in 1a: slice 1b follows before judging, so no change.
- `Database.run_status` used only by tests: kept, it is small and tested.

## Review changes (independent review, 2026-11-28)

**Applied:**
- **Interruptions:** deadline-based marking plus conditional writes, replacing "mark all running at boot", which is unsafe with a shared dev/prod database and overlapping deploys.
- **Stream order:** subscribe before replaying.
- **History:** compact (3 turns, from public events), replacing the full provider history. That removes the private `messages` column and the thinking-signature risk.
- **Budget:** the math fixed (no double counting); a Tavily credit cap added; quota errors end the run early.
- **Limits:** a per-browser key plus a per-IP ceiling, put to the owner (D-045), with forged-header protection.
- **Neon:** the sidebar never polls.
- **Security:** D-044 for the search-content exception.
- **Brief fields:** source ids instead of model-written URLs and dates.
- **Branch:** `main` merged in, and the stale O-24 references dropped.
- **Side features:** a "Drop first" list; a snapshot, a cache, unread dots and live reasoning summaries cut from M1.
- **Smaller items:** the reconnect managed by the hook (no CORS change); the deadline guard and the consecutive-error cap; the `writing` event; truthful error copy; partial text kept on failure; memory bounds; checks before any write; starter companies never SSI clients; the profile's outsourcing framing; `render.yaml` and smoke-test bookkeeping; plain-language decisions; the memory statement; prompt caching measured for Sonnet.

**Not applied:**
- An `instance_id` column: the deadline rule plus in-memory knowledge of a server's own runs is enough.
- Listing new env vars in hackathon.md: `.env.example` is their one place.
