# Roadmap

**Deadline:** submissions close **Mon 30 Nov 14:00 PKT**. The app then stays live until winners are announced (~mid-December).

**NOW:** M3 done 2026-11-29 (PRs #8 and #9, [plan](plans/2026-11-29-m3-lead-finder.md)): research → brief → Lead Finder (verified decision-maker, masked email) → Emailer → Sandbox mail in one message; reliability checks recorded, independent review fixed, smoke test passes, owner signed off. M3 dev spend $0.73 of the $1.00 cap the owner set (total $1.78 of the $5 dev cap). IMP-1 Sandbox mail done 2026-11-29 (PR #11; live, smoke test passes). M4 merged to `main` (PRs #13 and #14; built in parallel, D-023; [2026-11-29-m4-competitor-analyst](plans/2026-11-29-m4-competitor-analyst.md)): T1–T10 done (reliability checks recorded, polish): evals 14–17 and the merged-code re-run pass; battlecard UI; independent review fixed; 4a merged (PR #13), smoke test passes, live starter card gives brief, battlecard, lead and an email opening on a win point. M4 dev spend about $0.87, past the plan's $0.50 target: the owner asked for the merged-code eval re-run ($0.22) after seeing it would pass the target; the two full-chain runs (local T7, live T8) were $0.10 each. Key total about $2.80 of $25 (the last reading, $22.30 left, came before the live run), within the $5 dev cap.
**NEXT:** IMP-2 agent graph (metallic five-slot star, tool chips, zoom; [plan](plans/2026-11-29-imp2-agent-graph.md)) built on branch `Improvement-1-agent-graph`, merging after M5 (O-41). M5 (Timers, D-054) plan approved 2026-11-29 ([plan](plans/2026-11-29-m5-timers.md)); building 5a on branch `M5-timers` (T1 first). M4-T11 close: smoke test and owner sign-off left. Carry-overs: delete test chats before submission (M9, including IMP-2's live check chat; keep the starter domains' `lead_cache` rows, D-050). Known minor: the reply after a brief sometimes runs 3 sentences.
**WAITING ON OWNER:** O-40 (searches per day, deferred), M4 sign-off on the live app; O-16 (organizer questions). Optional: confirm Hunter's credit count in its dashboard (≈10 used means 1 credit per lookup).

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
| O-11 | Product principles 4, 6, 7 and the proposed non-goals in vision.md | decision | M1 plan | done | D-039; principle 4 edited in place for Sandbox mail (D-034) |
| O-26 | SSI's public website address (plus any other public pages worth using), for the SSI profile the main agent uses to judge fit. Public pages only (D-038) | action | M1 slice 1a (SSI profile) | done | ssidecisions.com's home page, kept very brief (owner, 2026-11-28); the owner sees the profile in M1-T3 |
| O-27 | Pull requests: `gh` isn't installed here, so **the owner opens each slice PR on GitHub** when Claude asks (owner's choice, 2026-11-28). After the review, Claude merges it by pushing `main` (the approved plan), which marks the PR merged | action | each slice's merge | todo | Each slice: Claude asks when a branch is ready |
| O-28 | Approve the three starter cards, or name others: **Formlabs** (3D printers, manufacturing), **Gymshark** (fitness apparel, e-commerce), **Zipline** (drone delivery). Real mid-size companies, none listed as clients on SSI's website | decision | M1-T11 (ship 1b) | done | Approved by the owner 2026-11-28. Checked against ssidecisions.com (named clients, the logo strip and page 1 of the case studies) |
| O-29 | Give a visitor their run back when it fails on our side? Proposed: yes for the per-browser and per-IP counts when the kind is `busy`, `rate_limit`, `unavailable`, `interrupted` or `search_unavailable`; no for `timeout`, `max_tokens` and `refusal`; the daily cap for everyone keeps counting every run, so the budget stays protected | decision | M1-T12 (a small change if yes) | done | Owner 2026-11-28: the easiest option, so no refunds and no code (D-046) |
| O-30 | Searches for judging: keep `SEARCHES_PER_DAY` 30 (so `RUNS_PER_DAY` 15), or set 60 and 30 for December? | decision | before judging (env vars in Render, or new defaults) | done | Owner 2026-11-28: `SEARCHES_PER_DAY` 120 (more Tavily accounts are available), so `RUNS_PER_DAY` 30 (the LLM figure). Every limit is an env var, tunable in Render without a code change ([budget math](agents/main-agent.md#evals)) |
| O-14 | Web-search provider: **Tavily** (D-043). Create the account, put `TAVILY_API_KEY` in `.env.local`, and in Render **when slice 1b ships** | action | M1 slice 1b | done | Done 2026-11-28: the key is in `.env.local` and Render (`/health` reports `search: configured`). Comparison: [M1 plan](plans/2026-11-28-m1-main-agent.md) |
| O-12 | Lead data source: **Hunter.io** (D-050). Put `HUNTER_API_KEY` in `.env.local`, and in Render before M3-T7 | action | M3-T2 live check; M3-T7 | done | Provider decided 2026-11-29 ([M3 plan](plans/2026-11-29-m3-lead-finder.md)); done 2026-11-29: key in `.env.local` and Render |
| O-25 | Who M2's emails go to, and the outbox's personal-data notice | decision | M2 plan | done | For M2, the user types the rep's address in the chat; any address is accepted; notices on the composer and outbox ([M2 plan](plans/2026-11-29-m2-emailer.md#emailer-docsagentsemailermd)). M3's Lead Finder replaces it |
| O-13 | Dummy sender email account and the judges' address | action | nothing | dropped | No email leaves the app (D-034) |
| O-15 | Image approach for social posts | decision | M7 | todo | [OQ-4](decisions.md#open-questions) |
| O-16 | Send the organizer question (the gateway's Anthropic format; the judges' address question is dropped, D-034) | action | nothing hard (D-015 assumes yes) | todo | [List](decisions.md#questions-for-the-organizers) |
| O-17 | Production freeze after the final submission | decision | M9 | done | D-006: no pushes at all after submission; no mechanism needed (D-023) |
| O-19 | Timers mechanism and notification channel (Claude proposes options) | decision | M5 | done | In-app notification the user runs, UTC stored, local time shown (owner, 2026-11-29; D-054) |
| O-20 | Install the Pydantic AI plugin for Claude Code (`claude plugin install pydantic-ai@claude-plugins-official`; name from research, check it in the catalog). It keeps Claude on current v2 APIs | action | M0 agent code | done | D-015; plugins change Claude's tooling, so the owner installs them. Installed 2026-11-28 |
| O-21 | Keep-alive pinger: a cron-job.org account and a job calling the backend's `/health` every ~10 min. **Set up last, on the final day** (owner's choice) | action | M9 | todo | D-017; Claude gives the exact URL and settings |
| O-18 | Confirm the registration email is the one used to submit | action | M9 | todo | Required by the portal |
| O-22 | Make the GitHub repo public, right before submitting; check it opens in a private window | action | M9 | todo | D-028 |
| O-23 | Optional: a git `pre-push` hook that runs the secret scan, so "before every push" (D-029) doesn't rely on memory. It is persistent config, so the owner decides and installs it; Claude can write the hook file | decision | nothing | todo | Suggested by the M0 code review |
| O-40 | Searches per day for the merged app: a run using every agent can reach 11 searches (main 4, Lead Finder 3, Competitor Analyst 4), so 15 runs need ~165 against `SEARCHES_PER_DAY` 120. Options: another Tavily key and ~300; `RUNS_PER_DAY` ~10–15; or accept refused late searches ("not found", never a crash) | decision | nothing hard (refused searches degrade) | todo | Deferred by the owner (2026-11-29); `SEARCHES_PER_DAY` stays 120 meanwhile. [M4 plan](plans/2026-11-29-m4-competitor-analyst.md#owner-actions) |
| O-41 | Merge order: M5 first; then IMP-2 (branch `Improvement-1-agent-graph`, cut from `M5-timers`) merges `origin/main` into itself and opens its PR; M9 after both (workflow §6) | decision | IMP-2 PR | todo | Proposed in the [IMP-2 plan](plans/2026-11-29-imp2-agent-graph.md) |
| O-42 | Copy `.env.local` into the IMP-2 worktree (`.claude/worktrees/improvement-1-agent-graph/`, its root), for one live cheap run that shows the graph's working state. Claude never handles the values | action | IMP2-T4 live check | todo | A replay can't show "working" (a finished run marks working calls failed) |

## Milestones

One milestone at a time for agent work (D-003); each has one plan, approved by the owner. Status: `todo` · `planning` · `doing` · `done`.

| M | Goal | Rubric | Needs | Status | Plan |
|---|---|---|---|---|---|
| M0 | **Foundation.** Stack sign-off (D-015, D-017, D-019); a $2 spend cap for M0 development calls (D-022); scaffold with build, typecheck, lint and tests, run locally (no CI, D-029); `.env.example`; LiteLLM client with Pydantic AI (D-015); the remaining gateway checks ([hackathon.md](hackathon.md#gateway-test-results)); Neon memory store (D-019); local secret scan; deploy from the repo (Vercel + Render, D-017); smoke-test script against the live URL; UI shell with the theme and the backend wake-up loader. No freeze mechanism (D-023) | Technical, Presentation | O-2…O-5, O-20 | done | [2026-11-28-m0-foundation](plans/2026-11-28-m0-foundation.md) |
| M1 | **Main agent (prospect deep-dive, D-041) + web search tool**, in slices, each deployed and checked live: **1a** the main agent alone, hooked to the UI reliably (goal → visible plan → events streamed), with the chat input, the chats sidebar (D-031), starter cards and the per-visitor limits (D-040); **1b** a shared `web_search` tool, used by the main agent now and by subagents later, its calls visible in the UI; **1c** polish to the [Definition of done](workflow.md#5-definition-of-done). Carry-overs from the M0 code review: stream the main agent's calls (a 90 s timeout can't fit Sonnet's 16k `max_tokens` non-streamed); enforce `stop_reason` `max_tokens`/`refusal` as failures; a client-IP read that a forged header can't fool, for the per-IP limit (D-040). The M1 plan must also set: how `web_search` results are treated as untrusted content and cited (engineering.md Security, Grounding); a cap on search calls and on the provider's credits (OQ-10); and reliability acceptance checks (the backend waking mid-run, a 429 or budget error mid-run, a page refresh during a run, two visitors at once, `max_tokens` or refusal stops) | Completeness, Presentation, Technical | O-14 | done | [2026-11-28-m1-main-agent](plans/2026-11-28-m1-main-agent.md) |
| M2 | **Emailer + outbox**: the first complete flow (main agent → Emailer). **2a** one message runs research → brief → Emailer → outbox (D-048); the Emailer writes from the checked brief, a code gate checks each draft, code saves it to the outbox page with a notice that no email leaves the app (D-034). The main ↔ Emailer handoff is the reusable, documented pattern (typed job and result, caps, the public event schema) that M3 onwards reuse. **2b** reliability checks like M1's, polish, close | Completeness, Business value | O-25 | done | [2026-11-29-m2-emailer](plans/2026-11-29-m2-emailer.md) |
| M3 | **Lead Finder** (Hunter.io, D-050) + qualification on the brief's fit (D-051): research → brief → Lead Finder → Emailer in one message. **3a** the flow end to end; **3b** reliability checks, polish, close | Completeness, Business value | O-12 | done | [2026-11-29-m3-lead-finder](plans/2026-11-29-m3-lead-finder.md) |
| M4 | **Competitor Analyst** (D-053): a battlecard of SSI's competitors for the prospect, with "how SSI wins" points the Emailer can lead with (D-049); built in parallel with M3 (D-023). **4a** the flow end to end, merged with M3, shipped; **4b** reliability checks, polish, close | Business value, Creativity | | doing | [2026-11-29-m4-competitor-analyst](plans/2026-11-29-m4-competitor-analyst.md) |
| M5 | **Timers** (D-054; a function, not an agent): the main agent schedules a prompt for later; when it is due, the open page shows a notification whose button runs it. Stored in UTC, shown in the browser's local time; demonstrable within one visit. The main agent can then run simple campaigns over time (for example a follow-up email in three days). The M5 plan carries D-054's "no fixed flows" into main-agent.md and its prompt's scope rule | Completeness, Business value, Creativity | | doing | [2026-11-29-m5-timers](plans/2026-11-29-m5-timers.md) |
| M6 | **Recorded demo runs** (D-040): real runs saved and replayed instantly, labelled as recorded, pinned at the top of the chat list (D-020); the first view and the fallback when the budget runs out or the gateway is busy | Presentation, Completeness | | todo | |
| M7 | **Social Media Creator**: the main agent calls it directly, or schedules it with a timer (for example "draft a post in two days"); the post shows when the user runs the notification | Presentation, Business value | O-15 | todo | |
| M8 | **Campaign Strategist** (optional): a multi-touch sequence (emails, posts, follow-ups over days) built on the brief, the competitor analysis and memory, each touch scheduled with a timer. The owner decides at M8 whether time allows it | Business value, Completeness | | todo | |
| M9 | Submission readiness: README, architecture diagram, presentation doc or slides (D-011), keep-alive pinger live (D-017), clean development rows from the live database (D-024), re-derive the run, search and budget caps across all flows (M1 plan), repo public (D-028), the tagline and README claim only shipped features, [rubric checklist](rubric.md#pre-submit-compliance-checklist), submission | All | O-18, O-21, O-22 | todo | |

**Why this order (D-033):** the main agent's link to the UI (M1) and its handoff to a subagent (M2) are the base every later agent builds on, so they are made reliable before more agents arrive. Every slice is a working, deployed app checked on the live URL: 1a proves streaming and deploy, 1b proves tool calling through the gateway, and M2 completes the first full flow with visible orchestration. After M4: timers first, so the main agent can already run simple campaigns over time; then recorded runs, the fallback that protects the pass/fail filter; then the agents that build on timers.

**Scope principle:** never cut one complete, polished flow with visible orchestration. The first such flow is M2's (D-033), so M1, M2 and M9 are the core. Everything else can be cut.

## Current milestone tasks

Only the current milestone has tasks, taken from its approved plan. The acceptance check for each task lives in the plan section it links to; it is not repeated here. Status: `todo` · `doing` · `review` · `done` · `blocked`.

| ID | Task | Plan section | Depends on | Touches | Session | Status |
|---|---|---|---|---|---|---|
| M3-T1 | Docs + config names | [Plan](plans/2026-11-29-m3-lead-finder.md#tasks) | approval | docs/, .env.example, render.yaml | M3 | done |
| M3-T2 | Hunter client + cache | [Plan](plans/2026-11-29-m3-lead-finder.md#hunter-client-apptoolsleadspy) | T1 | backend/app/tools/, backend/migrations/, backend/app/db.py, backend/app/config.py, backend/app/main.py, backend/scripts/smoke.py | M3 | done |
| M3-T3 | Lead Finder | [Plan](plans/2026-11-29-m3-lead-finder.md#lead-finder-appagentslead_finderpy-docsagentslead-findermd) | T2 | backend/app/agents/, backend/app/checks/, backend/app/tools/web_search.py | M3 | done |
| M3-T4 | Emailer + main agent edits | [Plan](plans/2026-11-29-m3-lead-finder.md#emailer-change-emailermd) | T3 | backend/app/agents/, backend/app/runs.py, backend/app/db.py | M3 | done |
| M3-T5 | UI | [Plan](plans/2026-11-29-m3-lead-finder.md#ui-uimd) | T4 | frontend/ | M3 | done |
| M3-T6 | Evals + cost | [Plan](plans/2026-11-29-m3-lead-finder.md#testing-and-evals) | T5 | backend/evals/, docs/agents/ | M3 | done |
| M3-T7 | Ship 3a | [Plan](plans/2026-11-29-m3-lead-finder.md#tasks) | T6 | any | M3 | done |
| M3-T8 | Reliability checks | [Plan](plans/2026-11-29-m3-lead-finder.md#tasks) | T7 | any | M3 | done |
| M3-T9 | Polish | [Plan](plans/2026-11-29-m3-lead-finder.md#tasks) | T8 | frontend/, docs/, README.md, CLAUDE.md | M3 | done |
| M3-T10 | Close M3 | [Plan](plans/2026-11-29-m3-lead-finder.md#tasks) | T9 | any | M3 | done |
| IMP-1 | Sandbox mail: the agents send to a sandbox email client (copy, prompts, eval check, rules edited in place) | [Plan](plans/2026-11-29-improvement-sandbox-mail.md) | owner approval | frontend/, backend/app/, backend/evals/, docs/, README.md | Improvement-sandbox-mail | done |
| IMP-2 | Agent graph as a metallic five-slot star (artboard F): tool chips with counters and details, Timers node, zoom buttons; frontend only. Merges after M5 (O-41) | [Plan](plans/2026-11-29-imp2-agent-graph.md) | owner approval | frontend/, docs/ | Improvement-1-agent-graph | doing |

### M4 tasks (in parallel with M3, D-023)

| ID | Task | Plan section | Depends on | Touches | Session | Status |
|---|---|---|---|---|---|---|
| M4-T1 | Docs + config names | [Plan](plans/2026-11-29-m4-competitor-analyst.md#tasks) | approval | docs/, CLAUDE.md, .env.example | M4 | done |
| M4-T2 | Shared groundwork (copied from M3) | [Plan](plans/2026-11-29-m4-competitor-analyst.md#shared-groundwork-copied-from-m3-not-rebuilt) | T1 | backend/app/checks/, backend/app/agents/ | M4 | done |
| M4-T3 | Competitor Analyst + check | [Plan](plans/2026-11-29-m4-competitor-analyst.md#competitor-analyst-appagentscompetitor_analystpy-docsagentscompetitor-analystmd) | T2 | backend/app/agents/, backend/app/checks/, backend/app/config.py | M4 | done |
| M4-T4 | Emailer + main agent edits | [Plan](plans/2026-11-29-m4-competitor-analyst.md#emailer-change-emailermd-d-063) | T3 | backend/app/agents/, backend/app/checks/, backend/app/runs.py, backend/app/db.py | M4 | done |
| M4-T5 | Evals + cost | [Plan](plans/2026-11-29-m4-competitor-analyst.md#testing-and-evals) | T4 | backend/evals/, docs/agents/ | M4 | done |
| M4-T6 | Merge `origin/main` (after M3) | [Plan](plans/2026-11-29-m4-competitor-analyst.md#tasks) | T5, M3 on `main` | any | M4 | done |
| M4-T7 | UI | [Plan](plans/2026-11-29-m4-competitor-analyst.md#ui-uimd-built-after-m3-is-merged-in) | T6 | frontend/ | M4 | done |
| M4-T8 | Ship 4a | [Plan](plans/2026-11-29-m4-competitor-analyst.md#tasks) | T7 | any | M4 | done |
| M4-T9 | Reliability checks | [Plan](plans/2026-11-29-m4-competitor-analyst.md#tasks) | T8 | any | M4 | done |
| M4-T10 | Polish | [Plan](plans/2026-11-29-m4-competitor-analyst.md#tasks) | T9 | frontend/, docs/, README.md, CLAUDE.md | M4 | done |
| M4-T11 | Close M4 | [Plan](plans/2026-11-29-m4-competitor-analyst.md#tasks) | T10 | any | M4 | doing |

### M5 tasks

| ID | Task | Plan section | Depends on | Touches | Session | Status |
|---|---|---|---|---|---|---|
| M5-T1 | Docs + config names | [Plan](plans/2026-11-29-m5-timers.md#tasks) | approval | docs/, CLAUDE.md, .env.example | M5 | done |
| M5-T2 | Timers store + API | [Plan](plans/2026-11-29-m5-timers.md#scheduled-runs-appapipy-appronspy) | T1 | backend/pyproject.toml, uv.lock, backend/migrations/, backend/app/, backend/evals/, backend/scripts/smoke.py | M5 | done |
| M5-T3 | `schedule_timer` + scheduled runs | [Plan](plans/2026-11-29-m5-timers.md#the-schedule_timer-tool-main-agent) | T2 | backend/app/agents/, backend/app/runs.py | M5 | done |
| M5-T4 | Emailer room | [Plan](plans/2026-11-29-m5-timers.md#emailer-room-for-other-emails-d-055-d-049-edit-emailermd) | T1 | backend/app/agents/, backend/app/checks/ | M5 | done |
| M5-T5 | UI | [Plan](plans/2026-11-29-m5-timers.md#ui-uimd) | T3 | frontend/ | M5 | done |
| M5-T6 | Evals + cost | [Plan](plans/2026-11-29-m5-timers.md#testing-and-evals) | T4, T5 | backend/evals/, docs/agents/ | M5 | done |
| M5-T7 | Ship 5a | [Plan](plans/2026-11-29-m5-timers.md#tasks) | T6 | any | M5 | doing |
| M5-T8 | Reliability checks | [Plan](plans/2026-11-29-m5-timers.md#reliability-checks-t8) | T7 | any | M5 | todo |
| M5-T9 | Polish | [Plan](plans/2026-11-29-m5-timers.md#tasks) | T8 | frontend/, docs/, README.md | M5 | todo |
| M5-T10 | Close M5 | [Plan](plans/2026-11-29-m5-timers.md#tasks) | T9 | any | M5 | todo |

**Planning steps** (like writing a milestone plan) have no task row and need no claim. **Claiming a task:** set it to `doing` with your session name (the session's title) and commit it. Each session edits the roadmap on its own working branch (D-023). Details: [workflow.md §6](workflow.md#6-parallel-sessions).
