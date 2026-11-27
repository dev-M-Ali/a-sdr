# Tracker

For medium and large tasks: claim a task by setting it to `doing` with your session name, committed on `main` **before** starting (see [workflow.md §6](workflow.md#6-parallel-development)). Status: `todo` · `doing` · `review` · `done` · `blocked`.

Deadline: **Mon 30 Nov 14:00 PKT**. The URL is shared and submitted only at the end (D-010).

## Timebox (PKT)

Proposed; the owner confirms.

| When | Target |
|---|---|
| Fri 27 | Stack set up; minimal app live on Vercel with a working LiteLLM call; UI shell and theme; flow 1 planned, reviewed and in progress |
| Sat 28, evening | Flow 1 meets the definition of done (deployed; URL still private) |
| Sun 29 | Next agents, one at a time |
| Mon 30, 10:00 | **Feature freeze:** polish, README, demo data, rubric checklist |
| Mon 30, 12:00 | **Final submission** (2 h buffer) → production freeze |

**Cut order if behind** (cut first → last; the owner confirms): extras → timers → generated images (fall back to text or templated graphics) → Social Media Creator → Campaign Strategist.
**Never cut:** one complete, polished flow with visible orchestration.

## Phases

| Phase | Goal | Exit criteria |
|---|---|---|
| 0. Foundation | Stack decided; repo and a minimal live app; LiteLLM working in prod; UI shell with the theme | Live URL answers through LiteLLM; model capabilities known (T-005) |
| 1. First flow | Main agent → first subagent → check step, visible and polished | [Definition of done](workflow.md#5-definition-of-done) |
| 2. Next agents, one at a time | Each new agent meets the definition of done before the next starts | Same |
| 3. Timers and notifications | Scheduling function in place | Demonstrable within one visit (OQ-6) |
| 4. Finish | Presentation doc/slides, final polish, README, demo data, submission | [Rubric checklist](rubric.md#pre-submit-compliance-checklist) all green |

**Proposed agent order** (the owner confirms):
1. Email Scraper, with a check step that qualifies or verifies leads.
2. Emailer, with a critic on the emails. This completes the SDR core the name promises and gives the clearest multi-agent pipeline.
3. Competitor Analyst.
4. Campaign Strategist, which builds on the competitor analysis and memory.
5. Social Media Creator.

If lead data (OQ-3) or the email setup (D-008) is blocked, start with Competitor Analyst instead: it has the lowest external risk.

## Tasks

| ID | Task | Phase | Status | Session | Notes |
|---|---|---|---|---|---|
| T-001 | Crawl the event site; write CLAUDE.md and docs; independent review | Prep | done | setup | 2026-11-26 |
| T-002 | Decide the tech stack (framework, memory store, scheduler, hosting) | 0 | todo | | Next round |
| T-003 | Resolve the open questions in decisions.md | 0 | todo | | Owner |
| T-004 | Receive the owner's theme; record it in ui.md | 0 | todo | | Owner |
| T-005 | When the LiteLLM values arrive (by email): run the `/models` check; confirm tool-calling and image support with the organizers and one test call using `tools` | 0 | todo | | `/models` lists names only. Full test list: [hackathon.md](hackathon.md#first-test-call-checklist-t-005) |
| T-006 | Repo, `.gitignore`, minimal app, first Vercel deploy with a LiteLLM call; decide the production-branch setup and whether to enforce Accept Edits in project settings | 0 | todo | | After T-002; owner approves settings. Gitignore `docs/official/`: the slides show the gateway base URL, and the repo is public |
| T-007 | Confirm the agent order, timebox and cut order | 0 | todo | | Owner |
| T-008 | Accounts and tools: GitHub, Vercel Hobby linked to GitHub, Node 20+ or Python 3.12+, `git config` | 0 | todo | | Owner; site says "set up early" |
| T-009 | Confirm that the registration email is the one used to submit | 4 | todo | | Owner; required by the register page |
| T-010 | Send the questions in decisions.md to the organizers | 0 | todo | | Owner |
| T-012 | Create the dummy sender email account; pick the judges' recipient address; check delivery into SSI mail | 1 | todo | | Owner; D-008. Before the Emailer plan |
| T-013 | Presentation doc or slides in the repo | 4 | todo | | D-011 |
| T-014 | Architecture diagram in the repo (README): agents, handoffs, tools | 4 | todo | | Slides: a way to show the orchestration |
| T-015 | Budget plan for the $25 (development vs. judging reserve, per-run caps, low-budget behaviour) | 0 | todo | | OQ-10; tech round |
| T-011 | Research how to build effective agents; write docs/agent-design.md; independent review | Prep | review | agent-research | 2026-11-27. Two independent reviews applied; split into agent-design.md, agent-design-sources.md, plans/2026-11-27-agent-reference-design.md and a hackathon.md checklist. Owner to approve and settle OQ-12 |
