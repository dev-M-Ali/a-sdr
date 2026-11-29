# A-SDR: Artificial Sales Development Representative

A multi-agent AI web app that does a company's outbound sales work: it researches prospects,
finds the right decision-maker, analyses competitors, writes personalized cold emails and
follow-ups, and shows every agent's steps as it works. Built for SSI's Agent-A-Thon 2026.

## Features

- **LLMs write, code verifies.** Every agent's output passes deterministic code checks before
  it reaches the screen: each fact must quote, word for word, a search result from this run, and
  no email may contain a link, a placeholder or a number its cited facts don't back. Failing items
  are removed; failing drafts go back to the agent with a list of fixes until they pass.
- **An orchestrator with a team of subagents.** A-SDR, the main agent, plans each request, does
  the research itself and hands the specialist work to subagents, each with its own tools, limits
  and checks. Its tools: `plan_update` (a live plan you watch), `web_search` (Tavily), `save_brief`
  (the prospect brief), `update_brief` (adds a missing website or a new fact to the brief later in
  the chat, checked the same way), `schedule_timer` (below), and one tool per subagent:
  - **Lead Finder:** finds the right decision-maker. Pages through Hunter.io's contacts and
    confirms each person's role on the web, moving to the next candidate when it can't. The
    people and their addresses are real (Hunter results are cached for 30 days, so repeat
    lookups cost nothing). Addresses are masked in the UI to respect their privacy while still
    proving the lookup is real; a single env var (`SHOW_FULL_EMAILS`) unmasks them.
  - **Competitor Analyst:** writes a battlecard of up to three firms likely to compete with SSI
    for the deal, with sourced facts on each and "how SSI wins" points tied to SSI's public profile.
    Runs its own web searches.
  - **Emailer:** writes any sales email (cold first touch, follow-up, meeting request) from the
    checked facts only. Code delivers each passing email to Sandbox mail, the app's built-in
    inbox, so a public demo never lands in a real person's inbox. Going to production only means
    swapping Sandbox mail for an email-sending API.
- **The right model for each job.** The main agent, which plans and judges, runs on Claude
  Sonnet; the subagents, which do narrower, checked work, run on the cheaper and faster Claude
  Haiku. Each agent's model is one env var, so it can be swapped without a code change.
- **Follow-ups on a timer.** Say "follow up in 3 days" or "Monday 9am" and the main agent's
  `schedule_timer` tool sets a timer, shown in your local time. When it's due, the main agent
  resumes the same chat and the Emailer writes a follow-up that refers back to the first email.
- **Lean, exact handoffs.** The main agent never retells one subagent's work to the next. It
  fills a small typed job with only what it must decide; code loads the actual brief, leads and
  battlecard from the database by reference and returns a short typed result. Context stays small
  and nothing gets lost or distorted in the retelling.
- **Persistent chats.** Every run and every step is saved in Postgres. Reopen a chat days later,
  or on another device, and the agents pick up from its briefs, leads and emails.
- **Watch the agents work.** Replies stream live, and an "Agents at work" graph shows each
  handoff and tool call as it happens. Runs execute on the server, so a refresh replays the
  run and keeps following it.
- **A recorded run, one click away.** "Watch a recorded run", below the starter cards, replays a
  real multi-turn chat (research, a battlecard, the decision-maker, an email and a follow-up on a
  timer) in about a minute without spending budget. It is pinned, read-only, and offered whenever
  a live run is refused or fails on our side (budget, daily caps, a busy gateway).
- **Safe with web content.** Search results reach the agents framed as untrusted text: a page
  with planted instructions ("ignore your rules and…") is ignored and never cited. Four live evals
  test exactly this, across research, emails, battlecards and timers.
- **Fair-use limits.** The URL is public with no login and a fixed AI budget, so per-browser,
  per-network and daily run limits, plus a budget floor, stop one visitor (or a script) from
  draining it, and keep the app up for everyone.
- **Secrets stay server-side.** Every key lives in host settings, logs redact them, and a secret
  scan covers the full git history.
- **Live evals.** 24 end-to-end cases run against the real model: full flows, made-up companies,
  weak fits, timers, a missing website and four planted prompt injections
  ([`backend/evals/`](backend/evals/main_agent.py)).

## Not completed

Planned, but cut to keep the shipped agents solid before the deadline:

- **Social Media Creator:** a subagent that drafts social posts from the brief, called directly
  or scheduled on a timer ("draft a post in two days").
- **Campaign Strategist:** a subagent that plans a multi-touch campaign (emails, posts and
  follow-ups over several days) from the brief and the battlecard, each touch on a timer.

## Stack

- **Backend:** Python 3.14, FastAPI, [Pydantic AI](https://ai.pydantic.dev) agents calling Claude
  through the organizers' LiteLLM gateway. Hosted on Render.
- **Memory:** Neon Postgres (JSONB documents).
- **Frontend:** React + TypeScript + Vite. Hosted on Vercel.

## Run locally

Needs Python 3.14 with [uv](https://docs.astral.sh/uv/), Node 22, and the values named in
[`.env.example`](.env.example) in a `.env.local` file at the repo root (never committed).

```
cd backend && uv sync && uv run uvicorn app.main:app --port 8000
cd frontend && npm ci && npm run dev
```

Then open http://localhost:5173.

## Docs

Project docs, decisions and plans live in [`docs/`](docs/GUIDE.md).
