# Roadmap

**Deadline:** submissions close **Mon 30 Nov 14:00 PKT**. The app then stays live until winners are announced (~mid-December).

**NOW:** M1 ([plan](plans/2026-11-28-m1-main-agent.md), approved 2026-11-28) on branch `M1-main-agent`: T1–T10 done (slice 1a live at https://a-sdr.vercel.app; slice 1b built: `web_search`, starter cards (waiting on O-28), evals 5/5 on Sonnet); M1-T11 (ship 1b: independent review, then the owner's PR) in progress. Handoff: [implementation notes](plans/2026-11-28-m1-main-agent.md#implementation-notes-handoff-2026-11-28).
**NEXT:** M1-T12 (reliability checks), T13 (polish), T14 (close M1).
**WAITING ON OWNER:** O-28 (approve the starter cards), O-29 (refund failed runs?), O-30 (searches for judging), O-16 (organizer questions).

Update these three lines whenever a task starts or finishes.

## Owner queue

Decisions and hands-on actions only the owner can do, listed **before** they are needed. When a task needs the owner, add a row here and move on to unblocked work ([CLAUDE.md](../CLAUDE.md#how-we-work)). Ordered by what each item blocks. Status: `todo` · `done` · `dropped`.

| ID | Item | Type | Blocks | Status | Details |
|---|---|---|---|---|---|
| O-1 | Put the LiteLLM values in `.env.local` (and later in the host's env vars). Claude never handles the values. | action | M0 gateway test | done | `.env.local` done 2026-11-28; host env vars at the M0 deploy. Names: [hackathon.md](hackathon.md#litellm) |
| O-2 | Sign off the stack, including the memory store (comes with the M0 plan) | decision | M0 | done | Signed off with the [M0 plan](plans/2026-11-28-m0-foundation.md) on 2026-11-28 |
| O-3 | Database values ready: Neon free (region AWS Singapore, Postgres 18), its **pooled** connection string in `.env.local` as `DATABASE_URL`; local Postgres 18 with an empty `asdr_test` database, its connection string in `.env.local` as `TEST_DATABASE_URL`. Claude never handles the values | action | M0-T5 | done | D-019, D-024. The Vercel and Render accounts moved to O-24 |
| O-24 | **First deploy (M0-T11), done by the owner:** Vercel Hobby and Render free accounts linked to GitHub (private repo access), merge `M0-foundation` into `main`, create the Render Blueprint and the Vercel project, set their env vars, run the smoke test, sign off M0 | action | M0 sign-off; M1's live checks | done | Done 2026-11-28: every smoke check passed, owner signed off. Steps: [hackathon.md](hackathon.md#deploy-notes-from-the-guide) |
| O-4 | Project permission allowlist: a narrow list of safe commands plus `defaultMode: acceptEdits` in a committed `.claude/settings.json` | decision | M0 (fewer remote prompts) | done | Proposed in the [M0 plan, appendix A](plans/2026-11-28-m0-foundation.md#appendix-a-proposed-allowlist-o-4-the-owner-adds-it); only the owner adds it ([hard rules](../CLAUDE.md#hard-rules)) |
| O-5 | UI theme (colors, type, mood, references) | action | M0 UI shell | done | Sage, D-021; tokens in [ui.md](ui.md#theme) |
| O-6 | Budget plan for the $25: dev vs. judging reserve, per-run caps, low-budget behaviour | decision | M1 plan | done | Dev cap $5 in total (D-036); per-run caps and low-budget behaviour go in the M1 plan ([OQ-10](decisions.md#open-questions)) |
| O-7 | Differentiating angle | decision | M1 plan | done | D-037 |
| O-8 | Demo company | decision | M1 plan | done | D-038: SSI's own SDR, B2B |
| O-9 | Agent order | decision | M1 plan | done | D-033: main agent + web search, then Emailer, then Lead Finder |
| O-10 | Research proposals not yet adopted: starter cards auto-run, recorded-run fallback, build tiers, reference design as the M1 input, per-IP limiter | decision | M1 plan | done | D-040 |
| O-11 | Product principles 4, 6, 7 and the proposed non-goals in vision.md | decision | M1 plan | done | D-039; principle 4's "send" now means storing in the outbox (D-034) |
| O-26 | SSI's public website address (plus any other public pages worth using), for the SSI profile the main agent uses to judge fit. Public pages only (D-038) | action | M1 slice 1a (SSI profile) | done | ssidecisions.com's home page, kept very brief (owner, 2026-11-28); the owner sees the profile in M1-T3 |
| O-27 | Pull requests: `gh` isn't installed here, so **the owner opens each slice PR on GitHub** when Claude asks (owner's choice, 2026-11-28). After the review, Claude merges it by pushing `main` (the approved plan), which marks the PR merged | action | each slice's merge | todo | Next: slice 1b, `M1-main-agent` → `main` (M1-T11) |
| O-28 | Approve the three starter cards, or name others: **Formlabs** (3D printers, manufacturing), **Gymshark** (fitness apparel, e-commerce), **Zipline** (drone delivery). Real mid-size companies, none listed as clients on SSI's website | decision | M1-T11 (ship 1b) | todo | Checked against ssidecisions.com 2026-11-28 (named clients, the logo strip and page 1 of the case studies). A local Haiku run on Formlabs gave a brief with 5 of 5 facts verified |
| O-29 | Give a visitor their run back when it fails on our side? Proposed: yes for the per-browser and per-IP counts when the kind is `busy`, `rate_limit`, `unavailable`, `interrupted` or `search_unavailable`; no for `timeout`, `max_tokens` and `refusal`; the daily cap for everyone keeps counting every run, so the budget stays protected | decision | M1-T12 (a small change if yes) | todo | Numbers (M1-T10): a deep-dive costs about $0.025, and a failed run less, since it stops early. Without refunds, two gateway hiccups cost a judge 2 of their 5 runs |
| O-30 | Searches for judging: keep `SEARCHES_PER_DAY` 30 (so `RUNS_PER_DAY` 15), or set 60 and 30 for December? | decision | before judging (env vars in Render, or new defaults) | todo | Tavily's 1,000 free credits refill on 1 December; over ~16 judging days that is ~60 a day. The LLM budget allows ~31 runs a day ([budget math](agents/main-agent.md#evals)). 15 runs a day is shared by every judge, follow-ups included. Risk at 60: if judging runs past ~17 December, search runs dry and runs end with "Web search is unavailable" |
| O-14 | Web-search provider: **Tavily** (D-043). Create the account, put `TAVILY_API_KEY` in `.env.local`, and in Render **when slice 1b ships** | action | M1 slice 1b | done | Done 2026-11-28: the key is in `.env.local` and Render (`/health` reports `search: configured`). Comparison: [M1 plan](plans/2026-11-28-m1-main-agent.md) |
| O-12 | Lead data source (the owner wants one business-email scraper); create the account and put its key in `.env.local` and Render | decision + action | M3 | todo | [OQ-3](decisions.md#open-questions) |
| O-25 | Who M2's emails go to, and the outbox's personal-data notice | decision | M2 plan | todo | [OQ-14](decisions.md#open-questions) |
| O-13 | Dummy sender email account and the judges' address | action | nothing | dropped | No email leaves the app (D-034) |
| O-15 | Image approach for social posts | decision | M6 | todo | [OQ-4](decisions.md#open-questions) |
| O-16 | Send the organizer question (the gateway's Anthropic format; the judges' address question is dropped, D-034) | action | nothing hard (D-015 assumes yes) | todo | [List](decisions.md#questions-for-the-organizers) |
| O-17 | Production freeze after the final submission | decision | M9 | done | D-006: no pushes at all after submission; no mechanism needed (D-023) |
| O-19 | Timers mechanism and notification channel (Claude proposes options) | decision | M7 | todo | [OQ-6](decisions.md#open-questions) |
| O-20 | Install the Pydantic AI plugin for Claude Code (`claude plugin install pydantic-ai@claude-plugins-official`; name from research, check it in the catalog). It keeps Claude on current v2 APIs | action | M0 agent code | done | D-015; plugins change Claude's tooling, so the owner installs them. Installed 2026-11-28 |
| O-21 | Keep-alive pinger: a cron-job.org account and a job calling the backend's `/health` every ~10 min. **Set up last, on the final day** (owner's choice) | action | M9 | todo | D-017; Claude gives the exact URL and settings |
| O-18 | Confirm the registration email is the one used to submit | action | M9 | todo | Required by the portal |
| O-22 | Make the GitHub repo public, right before submitting; check it opens in a private window | action | M9 | todo | D-028 |
| O-23 | Optional: a git `pre-push` hook that runs the secret scan, so "before every push" (D-029) doesn't rely on memory. It is persistent config, so the owner decides and installs it; Claude can write the hook file | decision | nothing | todo | Suggested by the M0 code review |

## Milestones

One milestone at a time for agent work (D-003); each has one plan, approved by the owner. Status: `todo` · `planning` · `doing` · `done`.

| M | Goal | Rubric | Needs | Status | Plan |
|---|---|---|---|---|---|
| M0 | **Foundation.** Stack sign-off (D-015, D-017, D-019); a $2 spend cap for M0 development calls (D-022); scaffold with build, typecheck, lint and tests, run locally (no CI, D-029); `.env.example`; LiteLLM client with Pydantic AI (D-015); the remaining gateway checks ([hackathon.md](hackathon.md#gateway-test-results)); Neon memory store (D-019); local secret scan; deploy from the repo (Vercel + Render, D-017); smoke-test script against the live URL; UI shell with the theme and the backend wake-up loader. No freeze mechanism (D-023) | Technical, Presentation | O-2…O-5, O-20 | done | [2026-11-28-m0-foundation](plans/2026-11-28-m0-foundation.md) |
| M1 | **Main agent (prospect deep-dive, D-041) + web search tool**, in slices, each deployed and checked live: **1a** the main agent alone, hooked to the UI reliably (goal → visible plan → events streamed), with the chat input, the chats sidebar (D-031), starter cards and the per-visitor limits (D-040); **1b** a shared `web_search` tool, used by the main agent now and by subagents later, its calls visible in the UI; **1c** polish to the [Definition of done](workflow.md#5-definition-of-done). Carry-overs from the M0 code review: stream the main agent's calls (a 90 s timeout can't fit Sonnet's 16k `max_tokens` non-streamed); enforce `stop_reason` `max_tokens`/`refusal` as failures; a client-IP read that a forged header can't fool, for the per-IP limit (D-040). The M1 plan must also set: how `web_search` results are treated as untrusted content and cited (engineering.md Security, Grounding); a cap on search calls and on the provider's credits (OQ-10); and reliability acceptance checks (the backend waking mid-run, a 429 or budget error mid-run, a page refresh during a run, two visitors at once, `max_tokens` or refusal stops) | Completeness, Presentation, Technical | O-14 | doing | [2026-11-28-m1-main-agent](plans/2026-11-28-m1-main-agent.md) |
| M2 | **Emailer + outbox + email critic**: the first complete flow (main agent → Emailer → critic). **2a** the Emailer subagent; each email it sends is stored by code in an outbox table, shown in an in-app email client (a page or modal) with a notice that no email leaves the app (D-034). Refine the main ↔ Emailer handoff until it is reliable and free of quirks: it is the base for every later agent, so the M2 plan delivers it as a reusable, documented pattern (typed brief and result, caps, the public event schema) that M3 onwards reuse, with reliability checks like M1's plus a gap round. **2b** add the email critic (a check step that can send an email back, at most 2 revisions) and re-check the interactions. **2c** polish | Completeness, Business value | O-25 | todo | |
| M3 | Lead Finder (Email Scraper) + qualification check | Completeness, Business value | O-12 | todo | |
| M4 | Competitor Analyst (uses M1's web search) | Business value, Creativity | | todo | |
| M5 | Campaign Strategist (builds on the competitor analysis and memory) | Business value, Completeness | | todo | |
| M6 | Social Media Creator | Presentation, Business value | O-15 | todo | |
| M7 | Timers (a function, not an agent; demonstrable within one visit, OQ-6) | Completeness | O-19 | todo | |
| M8 | **Recorded demo runs** (D-040): real runs saved and replayed instantly, labelled as recorded, pinned at the top of the chat list (D-020); the first view and the fallback when the budget runs out or the gateway is busy | Presentation, Completeness | | todo | |
| M9 | Submission readiness: README, architecture diagram, presentation doc or slides (D-011), keep-alive pinger live (D-017), clean development rows from the live database (D-024), re-derive the run, search and budget caps across all flows (M1 plan), repo public (D-028), the tagline and README claim only shipped features, [rubric checklist](rubric.md#pre-submit-compliance-checklist), submission | All | O-18, O-21, O-22 | todo | |

**Why this order (D-033):** the main agent's link to the UI (M1) and its handoff to a subagent (M2) are the base every later agent builds on, so they are made reliable before more agents arrive. Every slice is a working, deployed app checked on the live URL: 1a proves streaming and deploy, 1b proves tool calling through the gateway, and M2 completes the first full flow with visible orchestration.

**Scope principle:** never cut one complete, polished flow with visible orchestration. The first such flow is M2's (D-033), so M1, M2 and M9 are the core. Everything else can be cut.

## Current milestone tasks

Only the current milestone has tasks, taken from its approved plan. The acceptance check for each task lives in the plan section it links to; it is not repeated here. Status: `todo` · `doing` · `review` · `done` · `blocked`.

| ID | Task | Plan section | Depends on | Touches | Session | Status |
|---|---|---|---|---|---|---|
| M1-T1 | Bookkeeping | [Tasks](plans/2026-11-28-m1-main-agent.md#tasks) | approval | docs/ | M1 | done |
| M1-T2 | Storage | [Data](plans/2026-11-28-m1-main-agent.md#data-migration-002-additive-d-024) | T1 | backend/app/db.py, backend/migrations/ | M1 | done |
| M1-T3 | Main agent core | [Main agent](plans/2026-11-28-m1-main-agent.md#main-agent) | T1 | backend/app/agents/ | M1 | done |
| M1-T4 | Run engine | [Public events](plans/2026-11-28-m1-main-agent.md#public-events-the-backend--ui-contract-t1-copies-it-into-the-agent-doc) | T2, T3 | backend/app/runs.py, backend/app/main.py | M1 | done |
| M1-T5 | API + limits | [API](plans/2026-11-28-m1-main-agent.md#api), [Limits](plans/2026-11-28-m1-main-agent.md#limits-and-budget-d-040-oq-10) | T4 | backend/app/api.py, backend/app/limits.py, backend/scripts/smoke.py, render.yaml, .env.example | M1 | done |
| M1-T6 | UI for 1a | [UI](plans/2026-11-28-m1-main-agent.md#ui-uimd) | T5 | frontend/ | M1 | done |
| M1-T7 | Ship 1a | [Tasks](plans/2026-11-28-m1-main-agent.md#tasks) | T6 | any | M1 | done |
| M1-T8 | `web_search` | [web_search](plans/2026-11-28-m1-main-agent.md#web_search-shared-tool-1b) | T7 | backend/app/tools/ | M1 | done |
| M1-T9 | Brief + source check + starter cards | [Source check](plans/2026-11-28-m1-main-agent.md#source-check-m1s-check-step-code-only) | T8 | backend/app/checks/, backend/app/runs.py, frontend/ | M1 | done |
| M1-T10 | Evals + cost | [Testing and evals](plans/2026-11-28-m1-main-agent.md#testing-and-evals) | T9, O-14 | backend/evals/, backend/scripts/, docs/agents/ | M1 | done |
| M1-T11 | Ship 1b | [Tasks](plans/2026-11-28-m1-main-agent.md#tasks) | T10 | any | M1 | doing |
| M1-T12 | Reliability checks | [Verification](plans/2026-11-28-m1-main-agent.md#verification-end-to-end-on-the-live-url) | T11 | any | M1 | todo |
| M1-T13 | Polish | [Tasks](plans/2026-11-28-m1-main-agent.md#tasks) | T12 | frontend/, docs/, README.md | M1 | todo |
| M1-T14 | Close M1 | [Tasks](plans/2026-11-28-m1-main-agent.md#tasks) | T13 | any | M1 | todo |

**Planning steps** (like writing a milestone plan) have no task row and need no claim. **Claiming a task:** set it to `doing` with your session name (the session's title) and commit it. One session at a time (D-023), so the roadmap is edited on the working branch. Details: [workflow.md §6](workflow.md#6-parallel-sessions).
