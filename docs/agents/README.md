# Agents

Each agent has a contract doc here, created from [_template.md](_template.md) when work on it starts (e.g. `email-scraper.md`). These docs are the **interfaces between agents**: a session building one agent reads the docs of the agents it calls or is called by, not their code.

## Roster

| Agent | Role (one line) | Status | Doc |
|---|---|---|---|
| Main agent (A-SDR) | Talks to the user, plans, delegates to subagents, combines results; uses the shared web search tool. In M1, alone: the prospect deep-dive (D-041) | building | [main-agent.md](main-agent.md) |
| Emailer | Writes personalized emails (all fields); finished emails are stored in the in-app outbox, and no email leaves the app (D-034) | planned | TBD |
| Email critic | Checks each email against its sources and a checklist in a fresh context; can send it back for revision | planned | TBD |
| Email Scraper | Finds leads for cold emailing via Outscraper or similar verified scrapers | planned | TBD |
| Social Media Creator | Creates posts: text plus image(s), no video | planned | TBD |
| Competitor Analyst | Competitor analysis | planned | TBD |
| Campaign Strategist | Plans campaigns: what to promote, platforms, suggested ads, budget | planned | TBD |
| Timers *(function, not an agent)* | Starts a new session or sends a notification at a set time | planned | TBD |

Status values: `planned` · `building` · `done` (meets the [definition of done](../workflow.md#5-definition-of-done)).

Scope of each capability: [vision.md](../vision.md#capabilities).
