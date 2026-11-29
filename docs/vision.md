# A-SDR: product vision

> The idea and product direction belong to the owner. Items marked **(proposed)** came from Claude and need the owner's confirmation.

## One line

**A-SDR (Artificial Sales Development Representative)** is an AI agent that helps with all the sales and marketing work, backed by a team of specialist subagents: finding leads, writing personalized cold emails, creating social posts, analysing competitors and planning campaigns. One person directs it from one web app.

**Angle (D-037):** a visible sales team that turns one brief into a full go-to-market. **Demo company (D-038):** A-SDR is SSI's own SDR, selling SSI's software development and outsourcing services (B2B), built only from public information.

## The problem

Prospecting, researching leads, writing personalized emails, keeping social channels active, watching competitors and planning campaigns is repetitive and slow, and SDR time is expensive. Small teams can't staff all of it.

## User

- **One user:** the operator (founder, sales or marketing lead). No user management and no login (D-007).
- **In the competition:** several judges, each using it alone on a public URL, possibly at the same time and over several weeks. Every flow must make sense without help. Judges share one app state (D-009).

## How it works (concept; the binding rules are in [engineering.md](engineering.md))

- A **main agent** (the A-SDR) is what the user talks to. It plans the work and delegates to **specialist subagents**.
- Subagents have distinct roles, use real tools/APIs, and hand results to each other.
- **Memory** (vector DBs or similar) holds the company profile, ideal customer, brand voice and past results, so later work builds on earlier work. Store: Neon Postgres, no vector DB in v0 (D-019).
- The UI shows the agents at work (see [ui.md](ui.md)).

## Capabilities

| # | Capability | Type | What it does |
|---|---|---|---|
| 1 | **Lead Finder** (email scraper) | Subagent | Finds a qualified company's decision-makers through Hunter.io and checks each on the web; emails are masked (D-050…D-052). |
| 2 | **Emailer** | Subagent | Writes each personalized email in full, every field included (recipient, subject, body, …), and sends it to Sandbox mail, the app's sandbox email client: no real inbox is reached (D-034). |
| 3 | **Social Media Creator** | Subagent | Creates social posts: text plus image(s). No video. The main agent calls it directly or schedules it with a timer (for example "a post in two days"; D-033). Whether it also publishes is open. **(proposed)** It produces ready-to-post drafts. |
| 4 | **Competitor Analyst** | Subagent | Competitor analysis: a battlecard of SSI's likely competitors for a prospect, with sourced facts and "how SSI wins" points that can steer the email (D-053, D-049). |
| 5 | **Campaign Strategist** | Expert subagent | Plans a multi-touch outreach sequence (emails, posts, follow-ups over days) from the brief, the competitor analysis and memory, and schedules each touch with a timer. Optional, last (D-033); until then the main agent builds simple campaigns with timers itself. |
| 6 | **Timers** | Plain function, not an agent | Schedules a prompt for later; when it is due, the app shows a notification whose button runs it, in the same chat or a new one (D-054). The main agent decides when and what to schedule; no fixed flows. |
| 7 | More | TBD | Only after 1–6 are done. |

Build order: [roadmap.md](roadmap.md#milestones). Each agent gets a contract doc in [agents/](agents/README.md) when work on it starts.

## Product principles

From the owner and the judges:
1. **One agent working well end to end before the next. Polish matters.**
2. **UI quality is a first-class feature** (see [ui.md](ui.md)).
3. **Real agent work, visibly:** agents plan, call tools, hand off, and the UI shows it (event guidance; drives the Completeness score).

Adopted by D-039 (5 by D-014). They are qualities of the core flows, never features of their own that delay them.
4. **No surprises:** real outward actions (a real send, publish or schedule) need the user's approval. The Emailer's send to Sandbox mail reaches no real inbox, so it is not one (D-034).
5. **Grounded** (adopted, D-014): personalization and analysis cite where facts came from; no invented claims about leads or competitors.
6. **Outputs look ready to use:** emails a salesperson would send, posts a marketer would publish, a plan a manager would fund.
7. **Demo-able in about a minute** by someone who has never seen it.

## Non-goals (for now)

- Login, user management or multi-tenancy (D-007).
- Video generation.
- Setting up or running ads.
- Any client, customer or internal SSI data (event rule).
- Auto-publishing to social networks; CRM integrations (D-039).

## Open product questions

Lead data and personal data, image generation: see [decisions.md](decisions.md#open-questions).
