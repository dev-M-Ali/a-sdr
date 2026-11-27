# Agents

Each agent has a contract doc here, created from [_template.md](_template.md) when work on it starts (e.g. `email-scraper.md`). These docs are the **interfaces between agents**: a session building one agent reads the docs of the agents it calls or is called by, not their code.

## Roster

| Agent | Role (one line) | Status | Doc |
|---|---|---|---|
| Main agent (A-SDR) | Talks to the user, plans, delegates to subagents, combines results | planned | TBD |
| Email Scraper | Finds leads for cold emailing via Outscraper or similar verified scrapers | planned | TBD |
| Emailer | Writes personalized emails (all fields) and sends them via a real email tool; in the demo the tool's code redirects every email to the judges' address (D-008) | planned | TBD |
| Social Media Creator | Creates posts: text plus image(s), no video | planned | TBD |
| Competitor Analyst | Competitor analysis | planned | TBD |
| Campaign Strategist | Plans campaigns: what to promote, platforms, suggested ads, budget | planned | TBD |
| Timers *(function, not an agent)* | Starts a new session or sends a notification at a set time | planned | TBD |

Status values: `planned` · `building` · `done` (meets the [definition of done](../workflow.md#5-definition-of-done)).

Scope of each capability: [vision.md](../vision.md#capabilities).
