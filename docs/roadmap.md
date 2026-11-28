# Roadmap

**Deadline:** submissions close **Mon 30 Nov 14:00 PKT**. The app then stays live until winners are announced (~mid-December).

**NOW:** M0's code is done on branch `M0-foundation` ([plan](plans/2026-11-28-m0-foundation.md)): T1–T10 done. T11, the first deploy, is the owner's (O-24, planned for 2026-11-29).
**NEXT:** M1 plan (needs O-6…O-12).
**WAITING ON OWNER:** O-24 (first deploy), O-6…O-12 (M1 decisions), O-4 (allowlist: plan appendix A), O-16 (organizer questions).

Update these three lines whenever a task starts or finishes.

## Owner queue

Decisions and hands-on actions only the owner can do, listed **before** they are needed. When a task needs the owner, add a row here and move on to unblocked work ([CLAUDE.md](../CLAUDE.md#how-we-work)). Ordered by what each item blocks. Status: `todo` · `done`.

| ID | Item | Type | Blocks | Status | Details |
|---|---|---|---|---|---|
| O-1 | Put the LiteLLM values in `.env.local` (and later in the host's env vars). Claude never handles the values. | action | M0 gateway test | done | `.env.local` done 2026-11-28; host env vars at the M0 deploy. Names: [hackathon.md](hackathon.md#litellm) |
| O-2 | Sign off the stack, including the memory store (comes with the M0 plan) | decision | M0 | done | Signed off with the [M0 plan](plans/2026-11-28-m0-foundation.md) on 2026-11-28 |
| O-3 | Database values ready: Neon free (region AWS Singapore, Postgres 18), its **pooled** connection string in `.env.local` as `DATABASE_URL`; local Postgres 18 with an empty `asdr_test` database, its connection string in `.env.local` as `TEST_DATABASE_URL`. Claude never handles the values | action | M0-T5 | done | D-019, D-024. The Vercel and Render accounts moved to O-24 |
| O-24 | **First deploy (M0-T11), done by the owner:** Vercel Hobby and Render free accounts linked to GitHub (private repo access), merge `M0-foundation` into `main`, create the Render Blueprint and the Vercel project, set their env vars, run the smoke test, sign off M0 | action | M0 sign-off; M1's live checks | todo | Steps: [hackathon.md](hackathon.md#deploy-notes-from-the-guide). Planned for 2026-11-29 |
| O-4 | Project permission allowlist: a narrow list of safe commands plus `defaultMode: acceptEdits` in a committed `.claude/settings.json` | decision | M0 (fewer remote prompts) | todo | Proposed in the [M0 plan, appendix A](plans/2026-11-28-m0-foundation.md#appendix-a-proposed-allowlist-o-4-the-owner-adds-it); only the owner adds it ([hard rules](../CLAUDE.md#hard-rules)) |
| O-5 | UI theme (colors, type, mood, references) | action | M0 UI shell | done | Sage, D-021; tokens in [ui.md](ui.md#theme) |
| O-6 | Budget plan for the $25: dev vs. judging reserve, per-run caps, low-budget behaviour | decision | M1 plan | todo | [OQ-10](decisions.md#open-questions) |
| O-7 | Differentiating angle | decision | M1 plan | todo | [OQ-8](decisions.md#open-questions) |
| O-8 | Demo company | decision | M1 plan | todo | [OQ-9](decisions.md#open-questions) |
| O-9 | Agent order (M1–M5 below) | decision | M1 plan | todo | [OQ-13](decisions.md#open-questions) |
| O-10 | Research proposals not yet adopted: starter cards auto-run, recorded-run fallback, build tiers, reference design as the M1 input, per-IP limiter | decision | M1 plan | todo | [OQ-12](decisions.md#open-questions) |
| O-11 | Product principles 4, 6, 7 and the proposed non-goals in vision.md | decision | M1 plan | todo | [vision.md](vision.md#product-principles) |
| O-12 | Lead data source; create the account and put its key in `.env.local` and Render | decision + action | M1 slice 1b | todo | [OQ-3](decisions.md#open-questions) |
| O-13 | Dummy sender email account; the judges' recipient address; check that SSI's mail filter delivers it | action | M2 | todo | [D-008](decisions.md#decisions), [OQ-2](decisions.md#open-questions) |
| O-14 | Web-search provider (e.g. Tavily): account and key | action | M3 | todo | |
| O-15 | Image approach for social posts | decision | M5 | todo | [OQ-4](decisions.md#open-questions) |
| O-16 | Send the organizer questions | action | M0 (gateway format), M2 (judges' address) | todo | [List](decisions.md#questions-for-the-organizers) |
| O-17 | Production freeze after the final submission | decision | M7 | done | D-006: no pushes at all after submission; no mechanism needed (D-023) |
| O-19 | Timers mechanism and notification channel (Claude proposes options) | decision | M6 | todo | [OQ-6](decisions.md#open-questions) |
| O-20 | Install the Pydantic AI plugin for Claude Code (`claude plugin install pydantic-ai@claude-plugins-official`; name from research, check it in the catalog). It keeps Claude on current v2 APIs | action | M0 agent code | done | D-015; plugins change Claude's tooling, so the owner installs them. Installed 2026-11-28 |
| O-21 | Keep-alive pinger: a cron-job.org account and a job calling the backend's `/health` every ~10 min. **Set up last, on the final day** (owner's choice) | action | M7 | todo | D-017; Claude gives the exact URL and settings |
| O-18 | Confirm the registration email is the one used to submit | action | M7 | todo | Required by the portal |
| O-22 | Make the GitHub repo public, right before submitting; check it opens in a private window | action | M7 | todo | D-028 |
| O-23 | Optional: a git `pre-push` hook that runs the secret scan, so "before every push" (D-029) doesn't rely on memory. It is persistent config, so the owner decides and installs it; Claude can write the hook file | decision | nothing | todo | Suggested by the M0 code review |

## Milestones

One milestone at a time for agent work (D-003); each has one plan, approved by the owner. Status: `todo` · `planning` · `doing` · `done`.

| M | Goal | Rubric | Needs | Status | Plan |
|---|---|---|---|---|---|
| M0 | **Foundation.** Stack sign-off (D-015, D-017, D-019); a $2 spend cap for M0 development calls (D-022); scaffold with build, typecheck, lint and tests, run locally (no CI, D-029); `.env.example`; LiteLLM client with Pydantic AI (D-015); the remaining gateway checks ([hackathon.md](hackathon.md#gateway-test-results)); Neon memory store (D-019); local secret scan; deploy from the repo (Vercel + Render, D-017); smoke-test script against the live URL; UI shell with the theme and the backend wake-up loader. No freeze mechanism (D-023) | Technical, Presentation | O-2…O-5, O-20 | doing | [2026-11-28-m0-foundation](plans/2026-11-28-m0-foundation.md) |
| M1 | **Main agent + Lead Finder (Email Scraper) + qualification check**, in slices, each deployed and checked live: **1a** main agent alone (goal → visible plan → events streamed to the UI), with the chat input and the chats sidebar (D-031); **1b** + Lead Finder with one real tool, handoff visible; **1c** + check step that can send work back; **1d** polish to the [Definition of done](workflow.md#5-definition-of-done). Carry-overs from the M0 code review: stream the main agent's calls (a 90 s timeout can't fit Sonnet's 16k `max_tokens` non-streamed); enforce `stop_reason` `max_tokens`/`refusal` as failures; uvicorn `--proxy-headers` if a per-IP limiter is adopted (O-10) | Completeness, all | O-6…O-12 | todo | |
| M2 | Emailer + email critic + send tool (D-008) | Completeness, Business value | O-13, O-16 | todo | |
| M3 | Competitor Analyst | Business value, Creativity | O-14 | todo | |
| M4 | Campaign Strategist (builds on the competitor analysis and memory) | Business value, Completeness | | todo | |
| M5 | Social Media Creator | Presentation, Business value | O-15 | todo | |
| M6 | Timers (a function, not an agent; demonstrable within one visit, OQ-6) | Completeness | | todo | |
| M7 | Submission readiness: README, architecture diagram, presentation doc or slides (D-011), keep-alive pinger live (D-017), clean development rows from the live database (D-024), repo public (D-028), [rubric checklist](rubric.md#pre-submit-compliance-checklist), submission | All | O-16, O-18, O-21, O-22 | todo | |

**Why M1 starts with the main agent:** every slice is a working, deployed app that can be checked on the live URL. 1a proves streaming and deploy; 1b proves tool calling through the gateway. The M1 plan may still build 1b's tool standalone first, as a task inside the slice.

**Scope principle:** never cut one complete, polished flow with visible orchestration. Everything else can be cut.

## Current milestone tasks

Only the current milestone has tasks, taken from its approved plan. The acceptance check for each task lives in the plan section it links to; it is not repeated here. Status: `todo` · `doing` · `review` · `done` · `blocked`.

| ID | Task | Plan section | Depends on | Touches | Session | Status |
|---|---|---|---|---|---|---|
| M0-T1 | Branch + plan + docs bookkeeping | [Tasks](plans/2026-11-28-m0-foundation.md#tasks) | | docs/ | M0 | done |
| M0-T2 | Backend scaffold | [Backend](plans/2026-11-28-m0-foundation.md#backend-t2) | T1 | backend/ | M0 | done |
| M0-T3 | LLM client | [LLM client](plans/2026-11-28-m0-foundation.md#llm-client-t3-following-engineeringmds-gateway-rules) | T2 | backend/app/llm.py | M0 | done |
| M0-T4 | Live gateway checks + spend | [Gateway checks](plans/2026-11-28-m0-foundation.md#live-gateway-checks-t4-d-022) | T3 | backend/scripts/, docs/ | M0 | done |
| M0-T5 | Neon memory store | [Neon](plans/2026-11-28-m0-foundation.md#neon-memory-store-t5-d-019-d-024) | T2, O-3 | backend/app/db.py, backend/migrations/ | M0 | done |
| M0-T6 | React UI shell | [UI shell](plans/2026-11-28-m0-foundation.md#react-ui-shell-t6-uimd) | T1 | frontend/ | M0 | done |
| M0-T7 | Local secret scan | [Secret scan](plans/2026-11-28-m0-foundation.md#local-secret-scan-t7-no-ci-in-m0-d-029) | T2 | backend/scripts/ | M0 | done |
| M0-T8 | Smoke-test script | [Smoke test](plans/2026-11-28-m0-foundation.md#smoke-test-t8) | T2, T6 | backend/scripts/smoke.py | M0 | done |
| M0-T9 | Docs to match reality | [Tasks](plans/2026-11-28-m0-foundation.md#tasks) | T2–T8 | CLAUDE.md, README.md, .env.example, docs/ | M0 | done |
| M0-T10 | Independent code review | [Tasks](plans/2026-11-28-m0-foundation.md#tasks) | T1–T9 | any | M0 | done |
| M0-T11 | Merge + deploy + live smoke test | [Deploy](plans/2026-11-28-m0-foundation.md#deploy-t11-last) | T10, O-24 | render.yaml, docs/roadmap.md | owner | blocked (the owner deploys, O-24) |

**Planning steps** (like writing a milestone plan) have no task row and need no claim. **Claiming a task:** set it to `doing` with your session name (the session's title) and commit it. One session at a time (D-023), so the roadmap is edited on the working branch. Details: [workflow.md §6](workflow.md#6-parallel-sessions).
