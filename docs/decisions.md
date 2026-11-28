# Decisions and open questions

Log a decision when it settles something a future session might question, and include the *why*. Newest last. Open questions are tracked in the [owner queue](roadmap.md#owner-queue); their context lives here.

## Decisions

| ID | Date | Decision | Why |
|---|---|---|---|
| D-001 | 2026-11-26 | Docs: lean `CLAUDE.md` + `docs/GUIDE.md` router + one doc per topic; agent contracts in `docs/agents/`; plans in `docs/plans/`. | Keeps per-session context small; agent docs double as interfaces for parallel work. |
| D-002 | 2026-11-26 | Task sizing and the independent review protocol, as written in CLAUDE.md. | Owner's rule. |
| D-003 | 2026-11-26 | One agent working end to end and polished before starting the next. | Judges' advice; Completeness rewards working flows over breadth. |
| D-004 | 2026-11-26 | New agents' personalities and system prompts come from `/anthropic-skills:prompt-engineer`. | Owner's rule. |
| D-005 | 2026-11-26 | Pre-kickoff work is docs, planning and account setup only; app code starts at kickoff (Fri 27 Nov 00:00 PKT). | Safest reading of the event's "build in one weekend". |
| D-006 | 2026-11-26 | **Production freeze after the final submission: no pushes to the deployed branch at all**, not even critical fixes (settled 2026-11-28). | The organizers allow no fixes after the deadline, and judges use the live URL for weeks, so the app must be stable when we submit. |
| D-007 | 2026-11-27 | No login and no user management: the app is open to anyone with the URL. | Event must-have: evaluators "open and use, with no login". Owner confirmed. |
| D-008 | 2026-11-27 | The **Emailer agent** writes each email in full, every field included (recipient, subject, body, …), and sends it through a **real email-sending tool**. The tool is our own code, and we adapt it as needed. In the demo it sends from a dummy account the owner creates and redirects every email to one fixed SSI judges' address. That redirect is a code rule, not a prompt rule. Credentials and the recipient address live in env vars, never in the repo. | The agent does the real work and judges see real sends, but no cold email ever reaches a scraped lead from a public URL. |
| D-009 | 2026-11-27 | Shared state across judges is accepted, **including shared writable memory**; no per-visitor workspaces. | Owner: fine for a demo. Reconfirmed after the caveat that one visitor's input can steer later runs ([research §10](research/agent-design.md#10-security-untrusted-content-and-outward-actions)). |
| D-010 | 2026-11-27 | The live URL is shared and submitted only at the very end. | Limits who can trigger sends and spend budget before judging. |
| D-011 | 2026-11-27 | A presentation doc or slides lives in the repo. | Owner confirmed it's allowed; it presents the app where no live pitch is guaranteed. |
| D-012 | 2026-11-27 | The builders are the owner and Claude Code; nobody else writes code. | Satisfies the event's "build on your own". |
| D-013 | 2026-11-27 | **Working model v2.** Development runs through Remote Control of a local Claude Code session in Accept Edits mode, never auto or bypass. The owner approves one plan per milestone; tasks inside an approved plan run without stopping, and off-plan or risky work comes back. Every plan opens with a TL;DR and a high-level flow. Owner needs go to an owner queue ahead of time. No timeline in the docs, only the deadline. Code-quality gates and per-slice independent code review replace human diff review. Owner-only rules live in rubric.md; CLAUDE.md keeps Claude's side. Spec: [plans/2026-11-27-docs-restructure-design.md](plans/2026-11-27-docs-restructure-design.md). | The owner steers remotely while Claude does most of the development; per-task approvals would stall it, and unreviewed code needs automated gates. |
| D-014 | 2026-11-27 | **Engineering rules adopted** ([engineering.md](engineering.md)): plan-then-execute orchestrated by code, with the main agent owning the chat; the system-prompt skeleton and constraints as input to `/anthropic-skills:prompt-engineer`; the research's 15 core rules, including grounding (vision principle 5); the gateway and API rules (unverified until the M0 gateway test); the default caps. Partly resolves OQ-12. | Separates binding rules from research so autonomous sessions know what they must follow. |
| D-015 | 2026-11-28 | **Backend in Python; agents built with Pydantic AI** (exact version pinned), using its `AnthropicModel` pointed at the gateway's **Anthropic-format endpoint** (`<LITELLM_BASE_URL>/messages`), never the OpenAI-format one. Flow sequencing stays in plain async Python, not a framework graph. Fallback: the plain Anthropic SDK + Pydantic (same client and gateway settings). Gateway test results: [hackathon.md](hackathon.md#gateway-test-results). | The gateway test showed that the Anthropic format keeps Sonnet 5.5's thinking blocks intact through tool loops; OpenAI-format clients drop them. Pydantic AI's Anthropic client never forces a tool call (Sonnet 5.5 rejects that), and its validate-and-retry output covers the gateway's unreliable JSON mode. It also ships usage limits, typed streaming events and an evals kit. LangGraph needs workarounds for JSON output on Sonnet 5.5; the OpenAI Agents SDK and CrewAI convert to the OpenAI format internally. |
| D-016 | 2026-11-28 | **External APIs with our own keys are allowed** (lead data, web search, email sending, image generation), on accounts the owner personally owns or SSI provides. **Never use client-provided Claude, Cursor or LLM keys**; all LLM calls go through our SSI LiteLLM key. | The organizers' rule: "use only SSI-provided or your personally owned tools". |
| D-017 | 2026-11-28 | **Frontend: React + TypeScript built with Vite (a static single-page app, no Next.js), on Vercel. Backend: Python (FastAPI) on Render's free tier**, both auto-deployed from the public repo's `main`. Render's free service sleeps after 15 min without traffic and takes ~30–60 s to wake, so: (1) **wake-up loader:** on page open the frontend pings the backend's `/health` in the background and, while it is down, shows a loader that explains the wait ([ui.md](ui.md#backend-wake-up)); (2) **keep-alive pinger:** an external cron-job.org job calls `/health` every ~10 min. It is set up **last, on the final day** (owner's choice; O-21). `/health` never calls the LLM. Render free-tier limits to respect: 750 instance hours per month per workspace (so only **one** always-on free service), restarts at any time (no in-process state), 512 MB RAM. Vite exposes every `VITE_*` variable to the browser, so no secret ever gets that prefix. Memory store: D-019. | All server logic is in Python, so Next.js's server features would go unused; Vite builds plain static files. Render removes Vercel's ~300 s request cap and the risk of Vercel's Python functions buffering streamed events. The frontend on Vercel loads instantly even while the backend wakes. Without the pinger, most judges would arrive to a sleeping backend. |
| D-018 | 2026-11-28 | **Orchestration: a star with agents-as-tools**, replacing D-014's "JSON plan run by code as a state machine" ([engineering.md](engineering.md#orchestration) rules 2–3). The main agent states its plan, then calls each subagent as a tool and adapts to results. Subagents never call or know about each other; missing input comes back as a `gaps` field, and the orchestrator decides whether to fill it. Code enforces the caps (subagent calls, gap rounds, budget, rate limit). This amends D-015's "flow sequencing in plain async Python": the orchestrator LLM now picks the next subagent, still with no framework graph. | Owner's choice. The evidence backs a central, validating orchestrator (error amplification 4.4× vs 17.2× for independent agents) and code-enforced caps against looping, but no study favours a fixed JSON plan over agents-as-tools ([research §1–2](research/agent-design.md#1-architecture-workflows-first-agent-loops-where-needed)). Agents-as-tools adapts mid-run without a re-plan step, is built into Pydantic AI, and makes hand-offs visible to judges. With no sibling mapping, adding an agent is a one-place change. |
| D-019 | 2026-11-28 | **Memory store: Neon Postgres (free plan), with memory kept as JSONB documents** read and written in plain Python (no ORM). Two layers: **run history** keyed by session (a random id per chat) and agent, and **shared knowledge** keyed by kind and subject; table design in the M0 plan. **Only the main agent writes shared knowledge**; it passes what a subagent needs into that subagent's call (fits D-018). **No vector DB in v0**; if semantic search is ever needed, use pgvector in the same database (it would still need an embedding source). Neon free limits: 1 GB Postgres per project, 100 compute-hours a month, 5 GB network transfer a month. **Using up compute-hours or transfer suspends the database until the next month**, so `/health` never queries it (the D-017 pinger would keep it awake) and large files stay out of it. Neon Object Storage (5 GB free per project) is available if files are ever needed (OQ-4); not used in v0. | Owner's choice. Neon is never deleted and wakes on the next query; Render Postgres is deleted after 30 days, and Supabase pauses after ~7 days idle until resumed by hand. Pinecone was rejected: it needs an embedding model the gateway doesn't serve, its free indexes may be archived after 7 days idle, and at a few dozen documents, loading the relevant ones into the prompt is more accurate than vector search ([research §8](research/agent-design.md#8-memory-and-shared-state)). |
| D-020 | 2026-11-28 | **The chat sidebar lists every visitor's chats**, not just this browser's (extends D-009). Safeguards **proposed** for the M1 plan (the owner decides): a short notice that chats are public, so visitors don't type personal data; seeded demo chats pinned at the top so the first screen stays presentable whatever earlier visitors did; no delete or rename of chats (anyone could wipe the demo). | Owner's choice: judges see the app in real use, and the shared history shows the agents' work across runs. |
| D-021 | 2026-11-28 | **UI theme: Sage**, from the owner's palette (`#BAD6B5`, `#88B586`, `#6C9F6D`, `#4B8352`), light and calm, Inter for the UI. Tokens in [ui.md](ui.md#theme). `#4B8352` is deepened to `#3E7045` for text and buttons. | Owner's choice after comparing five palettes on a design canvas. The deeper shade keeps text at 4.5:1 or more (`#4B8352` gives about 4.4:1 on white). |
| D-022 | 2026-11-28 | **M0 development LLM spend cap: $2, Haiku by default.** Sonnet only for checks that test Sonnet's own behaviour. Tests never call the LLM. | Owner's choice; the $25 must last through judging. |
| D-023 | 2026-11-28 | **No production-freeze mechanism; one Claude Code session at a time.** The owner starts every session and starts none after the final submission, so D-006 (no pushes after submission) needs no extra mechanism. With no parallel sessions, the roadmap is edited on the working branch. Amends [workflow.md](workflow.md) §6 and §7. | Owner's choice. The freeze rule only needs whoever can push to stop pushing. |
| D-024 | 2026-11-28 | **One Neon database for development and production.** Automated tests never touch it: they use a localhost-only `TEST_DATABASE_URL` (a local Postgres 18, matching Neon's version). While this holds, **migrations are additive only**, because a branch's migration reaches the live database before the merge. Development rows land in the live data, so M7 cleans them before submission. | Owner's choice (simpler than a Neon dev branch). |
| D-025 | 2026-11-28 | **Layout: chat beside the orchestration graph**, adopted as described in [ui.md](ui.md#layout). | The owner shaped it on the design canvas; serves Presentation and Completeness. |
| D-026 | 2026-11-28 | **M0 conventions:** `uv` for Python, exact pins in `uv.lock`; Python 3.14; `pydantic-ai-slim[anthropic]` pinned exactly, with our own small retry transport (Pydantic AI's can't read a 429's body to spot budget errors); sync `psycopg` 3 called through `asyncio.to_thread`, no ORM; npm with exact pins; ruff + mypy + pytest; oxlint (the Vite template's linter) + tsc + Vitest. Model names are constants in code, each with an explicit Pydantic AI profile; no `LITELLM_MODEL` variable. | Async psycopg doesn't run on Windows' default event loop, which uvicorn uses locally. Model names aren't secrets, and engineering.md ties each step's model to evals. `claude-haiku` is a gateway alias Pydantic AI doesn't recognise, so its behaviour must be set explicitly. |
| D-027 | 2026-11-28 | **Models: the main agent runs on Sonnet 5.5; every subagent, critics included, defaults to Haiku** and moves to Sonnet only when traces or evals show Haiku is too weak (competitor analysis is the likely first case). Amends [engineering.md](engineering.md#models-and-context). | Owner's choice; stretches the $25 budget while keeping the planning step strong. |
| D-028 | 2026-11-28 | **The repo goes public at M7, right before submission** (O-22). Render and Vercel deploy from the private repo until then, and the live URLs stay out of the docs until M7. Extends D-010. | A public repo exposes the code and a guessable backend address while the app can spend budget. Owner's choice. |
| D-029 | 2026-11-28 | **No CI in M0.** The quality gates (build, typecheck, lint, tests, secret scan) run locally before every push; the owner handles CI manually. Amends [workflow.md §5](workflow.md#5-definition-of-done). | Owner's choice. |
| D-030 | 2026-11-28 | **Structured output goes through Pydantic AI's output tool (`tool_choice: auto`) on both models, never native JSON (`output_config.format`).** Set once in `app/llm.py`'s model profiles. Amends [engineering.md](engineering.md#gateway-and-api-rules)'s JSON-output rule. | The M0 gateway check: native JSON failed validation twice on Haiku, while output tools worked on both models ([results](hackathon.md#gateway-test-results)). |
| D-031 | 2026-11-28 | **Chats live in a permanent left sidebar** (a "New chat" button and the list of past chats), replacing D-025's drawer over the chat ([ui.md](ui.md#layout)). **Built in M1 slice 1a, with the chat input**, not in M0. | Owner's choice. Before the main agent exists, a new chat couldn't take input and the list would hold only empty chats: a half-built control (ui.md principle 6). |

## Open questions

Each one has the trigger that forces a decision. Resolved: OQ-1 (D-007), OQ-2 (D-008; the delivery check is owner-queue O-13), OQ-11 (D-009), OQ-5 (folded into the M0 gateway test), OQ-7 (D-019).

**OQ-3 · Lead data, cost and personal data.** Scraped business contacts are public but belong to real people and cost credits (e.g. Outscraper). Judges using the app until mid-December keep spending credits, and anyone with the URL would see the scraped names and emails.
To settle:
- the provider and scrapers, and who pays;
- caching and seeded demo leads;
- masking or limiting personal fields in the demo, and not keeping scraped data longer than needed.

*Trigger:* before M1 slice 1b.

**OQ-4 · Image generation for social posts.** The key offers only Claude Sonnet 5.5 and Haiku 5.5, so **no image model through LiteLLM**. Options: an external image API (allowed with our own key, D-016; separate cost) or another approach (templated graphics, stock images). If images must be stored, Neon Object Storage is available (D-019); its downloads count toward Neon's 5 GB monthly transfer, and using that up suspends the database.
*Trigger:* before the M5 plan.

**OQ-6 · Timers on a stateless host, visible to judges.** Vercel has no background jobs or in-process timers, and free-plan cron is limited (verify the current limits). Options: an external scheduler service, a database-backed queue checked by cron or on page load, or another host.
Judges only score what they see, so timers must be demonstrable **within one visit**: short delays, a visible schedule, in-app notifications. The notification channel (in-app, email, other) is TBD.
*Trigger:* before the M6 plan.

**OQ-8 · Differentiating angle (Creativity criterion).** "AI SDR" is a crowded product category, and judges ask "is the idea fresh and specific?". Candidate angles **(proposed)**; the owner decides:
- *Visible sales team:* agents shown as colleagues on a live board, handing work over in real time.
- *One brief → full go-to-market:* competitor intel feeds the campaign plan, which feeds the emails and posts. Everything is connected through shared memory.
- *Trust layer:* a critic agent checks every personalized claim against its source before anything goes out.

*Trigger:* before the M1 plan (it shapes the UI and the demo).

**OQ-9 · Demo company.** Whose product does A-SDR sell in the demo? It must use public or made-up data: a fictional company, or one built only from public information (e.g. SSI's public website, never internal data). Framing it as a tool SSI's sales team or clients could use strengthens Business value.
*Trigger:* before the M1 plan.

**OQ-10 · Budget until mid-December.** The budget and rate limit are in [CLAUDE.md's hard rules](../CLAUDE.md#hard-rules); the key is valid until about 29 Dec. "Save some budget for it" is one of the organizers' winning moves. To settle: a development vs. judging-reserve split; per-run caps; Haiku for simple steps; caching and seeded demo runs; behaviour when the budget runs low (it must not crash: filter). Paid third-party APIs need the same plan.
*Trigger:* before the M1 plan.

**OQ-12 · Research proposals not yet adopted.** D-014 adopted part of the research, D-019 the "no vector DB in v0" proposal. Still proposed:
- starter cards auto-run, with the plan visible;
- a labelled recorded run as the instant first view and the fallback;
- the "what to build when" tiers ([research §0](research/agent-design.md#what-to-build-when-proposed));
- the [reference design](research/reference-design.md) as the input to the M1 plan;
- a per-IP rate limiter after flow 1.

*Trigger:* before the M1 plan.

**OQ-13 · Agent order.** Proposed order (the roadmap's M1–M5):
1. Main agent + Lead Finder (Email Scraper), with a check step that qualifies or verifies leads.
2. Emailer, with a critic on the emails. This completes the SDR core the name promises and gives the clearest multi-agent pipeline.
3. Competitor Analyst.
4. Campaign Strategist, which builds on the competitor analysis and memory.
5. Social Media Creator.

If lead data (OQ-3) or the email setup (D-008) is blocked, start with Competitor Analyst instead: it has the lowest external risk.
*Trigger:* before the M1 plan.

## Questions for the organizers

Owner-queue O-16. The slides say: "Unsure? Ask the organizers first."
1. Which SSI address should the demo send its emails to, and is that acceptable to them? (D-008)
2. The guide says to call LiteLLM with the `openai` library. Is calling the same gateway, with our key, through its Anthropic-format endpoint (`/v1/messages`) fine? (D-015)
