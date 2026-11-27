# Roadmap

**Deadline:** submissions close **Mon 30 Nov 14:00 PKT**. The app then stays live until winners are announced (~mid-December).

**NOW:** M0 planning: write the M0 plan (stack decision included) for the owner's approval.
**NEXT:** M0 tasks, once the plan is approved.
**WAITING ON OWNER:** O-3 (accounts), O-4 (allowlist, once proposed), O-16 (organizer questions). O-2 comes with the M0 plan.

Update these three lines whenever a task starts or finishes.

## Owner queue

Decisions and hands-on actions only the owner can do, listed **before** they are needed. When a task needs the owner, add a row here and move on to unblocked work ([CLAUDE.md](../CLAUDE.md#how-we-work)). Ordered by what each item blocks. Status: `todo` · `done`.

| ID | Item | Type | Blocks | Status | Details |
|---|---|---|---|---|---|
| O-1 | Put the LiteLLM values in `.env.local` (and later in the host's env vars). Claude never handles the values. | action | M0 gateway test | done | `.env.local` done 2026-11-28; host env vars at the M0 deploy. Names: [hackathon.md](hackathon.md#litellm) |
| O-2 | Sign off the stack, including the memory store (comes with the M0 plan) | decision | M0 | todo | All parts decided: backend and agent framework (D-015), React + Vite on Vercel and backend on Render (D-017), Neon Postgres memory (D-019). Signed off with the M0 plan |
| O-3 | Accounts ready: GitHub; Vercel Hobby (frontend) and Render free (backend), both linked to GitHub; Neon free, with its connection string in `.env.local` and Render's env vars (Claude never handles the value); Node 20+ and Python 3.12+; `git config` | action | M0 deploy | todo | D-017, D-019 |
| O-4 | Project permission allowlist: a narrow list of safe commands plus `defaultMode: acceptEdits` in a committed `.claude/settings.json` | decision | M0 (fewer remote prompts) | todo | Claude proposes the list; only the owner adds it ([hard rules](../CLAUDE.md#hard-rules)) |
| O-5 | UI theme (colors, type, mood, references) | action | M0 UI shell | done | Sage, D-021; tokens in [ui.md](ui.md#theme) |
| O-6 | Budget plan for the $25: dev vs. judging reserve, per-run caps, low-budget behaviour | decision | M1 plan | todo | [OQ-10](decisions.md#open-questions) |
| O-7 | Differentiating angle | decision | M1 plan | todo | [OQ-8](decisions.md#open-questions) |
| O-8 | Demo company | decision | M1 plan | todo | [OQ-9](decisions.md#open-questions) |
| O-9 | Agent order (M1–M5 below) | decision | M1 plan | todo | [OQ-13](decisions.md#open-questions) |
| O-10 | Research proposals not yet adopted: starter cards auto-run, recorded-run fallback, build tiers, reference design as the M1 input, per-IP limiter | decision | M1 plan | todo | [OQ-12](decisions.md#open-questions) |
| O-11 | Product principles 4, 6, 7 and the proposed non-goals in vision.md | decision | M1 plan | todo | [vision.md](vision.md#product-principles) |
| O-12 | Lead data source; create the account and put its key in `.env.local` and Vercel | decision + action | M1 slice 1b | todo | [OQ-3](decisions.md#open-questions) |
| O-13 | Dummy sender email account; the judges' recipient address; check that SSI's mail filter delivers it | action | M2 | todo | [D-008](decisions.md#decisions), [OQ-2](decisions.md#open-questions) |
| O-14 | Web-search provider (e.g. Tavily): account and key | action | M3 | todo | |
| O-15 | Image approach for social posts | decision | M5 | todo | [OQ-4](decisions.md#open-questions) |
| O-16 | Send the organizer questions | action | M0 (gateway format), M2 (judges' address) | todo | [List](decisions.md#questions-for-the-organizers) |
| O-17 | Production freeze after the final submission | decision | M0 freeze mechanism, M7 | done | D-006: no pushes at all after submission |
| O-19 | Timers mechanism and notification channel (Claude proposes options) | decision | M6 | todo | [OQ-6](decisions.md#open-questions) |
| O-20 | Install the Pydantic AI plugin for Claude Code (`claude plugin install pydantic-ai@claude-plugins-official`; name from research, check it in the catalog). It keeps Claude on current v2 APIs | action | M0 agent code | done | D-015; plugins change Claude's tooling, so the owner installs them. Installed 2026-11-28 |
| O-21 | Keep-alive pinger: a cron-job.org account and a job calling the backend's `/health` every ~10 min. **Set up last, on the final day** (owner's choice) | action | M7 | todo | D-017; Claude gives the exact URL and settings |
| O-18 | Confirm the registration email is the one used to submit | action | M7 | todo | Required by the portal |

## Milestones

One milestone at a time for agent work (D-003); each has one plan, approved by the owner. Status: `todo` · `planning` · `doing` · `done`.

| M | Goal | Rubric | Needs | Status | Plan |
|---|---|---|---|---|---|
| M0 | **Foundation.** Stack sign-off (D-015, D-017, D-019); a spend cap for M0 development calls; scaffold with build, typecheck, lint and tests; CI; `.env.example`; LiteLLM client with Pydantic AI (D-015); the remaining gateway checks ([hackathon.md](hackathon.md#gateway-test-results); the main test is done); deploy from the repo (Vercel + Render, D-017); smoke-test script against the live URL; production-branch and freeze mechanism (D-006), covering both hosts; UI shell with the theme and the backend wake-up loader | Technical, Presentation | O-2…O-5, O-20 | planning | |
| M1 | **Main agent + Lead Finder (Email Scraper) + qualification check**, in slices, each deployed and checked live: **1a** main agent alone (goal → visible plan → events streamed to the UI); **1b** + Lead Finder with one real tool, handoff visible; **1c** + check step that can send work back; **1d** polish to the [Definition of done](workflow.md#5-definition-of-done) | Completeness, all | O-6…O-12 | todo | |
| M2 | Emailer + email critic + send tool (D-008) | Completeness, Business value | O-13, O-16 | todo | |
| M3 | Competitor Analyst | Business value, Creativity | O-14 | todo | |
| M4 | Campaign Strategist (builds on the competitor analysis and memory) | Business value, Completeness | | todo | |
| M5 | Social Media Creator | Presentation, Business value | O-15 | todo | |
| M6 | Timers (a function, not an agent; demonstrable within one visit, OQ-6) | Completeness | | todo | |
| M7 | Submission readiness: README, architecture diagram, presentation doc or slides (D-011), keep-alive pinger live (D-017), [rubric checklist](rubric.md#pre-submit-compliance-checklist), submission | All | O-16, O-18, O-21 | todo | |

**Why M1 starts with the main agent:** every slice is a working, deployed app that can be checked on the live URL. 1a proves streaming and deploy; 1b proves tool calling through the gateway. The M1 plan may still build 1b's tool standalone first, as a task inside the slice.

**Scope principle:** never cut one complete, polished flow with visible orchestration. Everything else can be cut.

## Current milestone tasks

Only the current milestone has tasks, taken from its approved plan. The acceptance check for each task lives in the plan section it links to; it is not repeated here. Status: `todo` · `doing` · `review` · `done` · `blocked`.

| ID | Task | Plan section | Depends on | Touches | Session | Status |
|---|---|---|---|---|---|---|
| | *M0 tasks are added when the M0 plan is approved.* | | | | | |

**Planning steps** (like writing a milestone plan) have no task row and need no claim. **Claiming a task:** set it to `doing` with your session name (the session's title) and commit that to the local `main` before starting. Two `doing` tasks never share a **Touches** area. Details: [workflow.md §6](workflow.md#6-parallel-sessions).
