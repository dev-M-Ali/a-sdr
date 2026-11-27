# Decisions and open questions

Log a decision when it settles something a future session might question, and include the *why*. Newest last.

## Decisions

| ID | Date | Decision | Why |
|---|---|---|---|
| D-001 | 2026-11-26 | Docs: lean `CLAUDE.md` + `docs/GUIDE.md` router + one doc per topic; agent contracts in `docs/agents/`; plans in `docs/plans/`. | Keeps per-session context small; agent docs double as interfaces for parallel work. |
| D-002 | 2026-11-26 | Task sizing and the independent review protocol, as written in CLAUDE.md. | Owner's rule. |
| D-003 | 2026-11-26 | One agent working end to end and polished before starting the next. | Judges' advice; Completeness rewards working flows over breadth. |
| D-004 | 2026-11-26 | New agents' personalities and system prompts come from `/anthropic-skills:prompt-engineer`. | Owner's rule. |
| D-005 | 2026-11-26 | Pre-kickoff work is docs, planning and account setup only; app code starts at kickoff (Fri 27 Nov 00:00 PKT). | Safest reading of the event's "build in one weekend". |
| D-006 | 2026-11-26 | **(proposed)** Production freeze after the final submission; only owner-approved critical fixes. | Judges use the live URL for weeks; changes alter what's scored and can look like post-deadline work. |
| D-007 | 2026-11-27 | No login and no user management: the app is open to anyone with the URL. The judges-only login is dropped. Resolves OQ-1. | Event must-have: evaluators "open and use, with no login". Owner confirmed. |
| D-008 | 2026-11-27 | The **Emailer agent** writes each email in full, every field included (recipient, subject, body, …), and sends it through a **real email-sending tool**. The tool is our own code, and we adapt it as needed. In the demo it sends from a dummy account the owner creates and redirects every email to one fixed SSI judges' address. That redirect is a code rule, not a prompt rule. Credentials and the recipient address live in env vars, never in the repo. Resolves OQ-2. | The agent does the real work and judges see real sends, but no cold email ever reaches a scraped lead from a public URL. |
| D-009 | 2026-11-27 | Shared state across judges is accepted, **including shared writable memory**; no per-visitor workspaces. Resolves OQ-11. | Owner: fine for a demo. Reconfirmed after the caveat in [agent-design.md](agent-design.md) §10 (one visitor's input can steer later runs). |
| D-010 | 2026-11-27 | The live URL is shared and submitted only at the very end. | Limits who can trigger sends and spend budget before judging. |
| D-011 | 2026-11-27 | A presentation doc or slides lives in the repo. | Owner confirmed it's allowed; it presents the app where no live pitch is guaranteed. |
| D-012 | 2026-11-27 | The builders are the owner and Claude Code; nobody else writes code. | Satisfies the event's "build on your own". |

## Open questions

Each one has the trigger that forces a decision.

**OQ-1 · Judges' login.** Resolved by D-007 (no login).

**OQ-2 · Email sending from a public demo.** Resolved by D-008 (a dummy sender, with every email redirected to the judges' address). Still to check before the Emailer plan: that SSI's mail filter delivers mail from a brand-new account rather than quarantining it.

**OQ-3 · Lead data, cost and personal data.** Scraped business contacts are public but belong to real people and cost credits (e.g. Outscraper). Judges using the app until mid-December keep spending credits, and anyone with the URL would see the scraped names and emails.
To settle:
- the provider and scrapers, and who pays;
- caching and seeded demo leads;
- masking or limiting personal fields in the demo, and not keeping scraped data longer than needed;
- the key stays in a server-side env var.

*Trigger:* before the Email Scraper plan.

**OQ-4 · Image generation for social posts.** Confirmed by the kickoff slides: the key offers only Claude Sonnet 5.5 and Haiku 5.5, so **no image model through LiteLLM**. The owner will find another way later. Options: an external image API (separate key and cost; ask the organizers whether that's allowed) or another approach (templated graphics, stock images).
*Trigger:* T-005, before the Social Media Creator plan.

**OQ-5 · Tool calling support.** Mostly answered: the slides name `claude-sonnet-5-5` for "planning, reasoning, tool use". Still verify the gateway's behaviour with the test-call checklist (hackathon.md, T-005).
*Trigger:* T-005, before the first agent plan.

**OQ-6 · Timers on a stateless host, visible to judges.** Vercel has no background jobs or in-process timers, and free-plan cron is limited (verify the current limits). Options: an external scheduler service, a database-backed queue checked by cron or on page load, or another host.
Judges only score what they see, so timers must be demonstrable **within one visit**: short delays, a visible schedule, in-app notifications. The notification channel (in-app, email, other) is TBD.
*Trigger:* tech round.

**OQ-7 · Memory store.** The host keeps nothing between requests, so the vector DB or other memory must be a hosted service. *Trigger:* tech round.

**OQ-8 · Differentiating angle (Creativity criterion).** "AI SDR" is a crowded product category, and judges ask "is the idea fresh and specific?". Candidate angles **(proposed)**; the owner decides:
- *Visible sales team:* agents shown as colleagues on a live board, handing work over in real time.
- *One brief → full go-to-market:* competitor intel feeds the campaign plan, which feeds the emails and posts. Everything is connected through shared memory.
- *Trust layer:* a critic agent checks every personalized claim against its source before anything goes out.

*Trigger:* before the first agent plan (it shapes the UI and the demo).

**OQ-9 · Demo company.** Whose product does A-SDR sell in the demo? It must use public or made-up data: a fictional company, or one built only from public information (e.g. SSI's public website, never internal data). Framing it as a tool SSI's sales team or clients could use strengthens Business value.
*Trigger:* before the first agent plan.

**OQ-10 · Budget until mid-December.** The slides fix the numbers:
- **$25 in total, no refills**, shared between our development calls and weeks of judging;
- 60 requests/min, shared by all concurrent judges;
- the key is valid until about 29 Dec.

"Save some budget for it" is one of the organizers' winning moves. To settle: a development vs. judging-reserve split; per-run caps; Haiku for simple steps; caching and seeded or recorded demo runs; behaviour when the budget runs low (it must not crash: filter). Paid third-party APIs need the same plan.
*Trigger:* tech round.

**OQ-11 · State scope across judges.** Resolved by D-009 (shared state, including shared writable memory).

**OQ-12 · Adopt the agent-design research proposals.** [agent-design.md](agent-design.md) proposes defaults, and some of them change earlier choices:
- no vector DB in v0, vs. vision.md's "vector DBs or similar";
- give the system-prompt skeleton to `/anthropic-skills:prompt-engineer` as input (D-004);
- plan-then-execute, orchestrated by code, with the main agent owning the chat;
- starter cards auto-run with the plan visible;
- a labelled recorded run as the fallback;
- "what to build when" tiers for flow 1;
- the [reference design](plans/2026-11-27-agent-reference-design.md).

Full list and reasons: [agent-design.md §14](agent-design.md#14-inputs-to-open-decisions). That section also holds research inputs to OQ-2, 3, 5, 7, 8, 10 and 11.
**Facts that arrived after the research (kickoff slides, 2026-11-27):**
- two models (Sonnet 5.5 and Haiku 5.5), not one;
- a $25 budget with no refills;
- 60 requests/min.

Revisit the parts that assumed one model or an unknown spend cap. D-008 and D-009 settle its OQ-2 and OQ-11 inputs.
*Trigger:* before the flow-1 plan.

## Questions for the organizers (T-010)

The slides say: "Unsure? Ask the organizers first."
1. Can we use external APIs with our own keys: image generation (now required, since LiteLLM has no image model), lead scraping and email sending? (OQ-3, OQ-4)
2. Is pre-kickoff planning and documentation fine? (D-005)
3. Are critical fixes allowed after the deadline while judging runs, given "app stays up" and "repo matches the app"? (D-006)
4. Which SSI address should the demo send its emails to, and is that acceptable to them? (D-008)
