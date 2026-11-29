# A-SDR: Artificial Sales Development Representative

A multi-agent AI web app that does a company's outbound sales and marketing work: it finds leads,
writes personalized cold emails, creates social posts, analyses competitors and plans campaigns,
and shows every agent's steps as it works. Built for SSI's Agent-A-Thon 2026.

> **Status:** in development. The main agent, live web search, the Lead Finder, the Competitor Analyst, the Emailer
> (which sends to Sandbox mail), timers and a recorded demo run are live; the other agents are being added one at a time. The full
> README, with the architecture diagram, comes with the final submission.

## Features

Listed as each one ships (plan: [roadmap](docs/roadmap.md#milestones)).

- **A main agent you can chat with:** A-SDR, SSI's AI sales development rep, plans its work
  and answers in a live, streamed conversation. Its plan and progress show on an
  "Agents at work" panel next to the chat.
- **Prospect research with checked sources:** name a company, or click a starter card, and
  A-SDR plans the research, searches the web and writes a prospect brief: what the company does,
  recent signals, its fit with SSI's services and an opening line for a salesperson. Code checks
  every quote against the search result it cites, removes what it can't find, and shows the
  count on the brief ("Source check: 6 of 6 facts verified"). In a follow-up, when you need
  something the brief lacks (the company's website before outreach, or a figure such as
  revenue), A-SDR searches for it and adds it to the brief, checked the same way; the updated
  card marks what is new.
- **Cold emails from the brief, by a second agent:** the main agent hands the brief and the
  contact (a lead the Lead Finder verified, or an address you give) to the Emailer, a subagent
  that writes a short, specific first email from the checked facts only. Code checks every draft (length, no links or placeholders, no hype, every
  number backed by a cited fact) and sends a failing one back for a fix. The handoff shows on the
  "Agents at work" graph, the email appears in the chat, and every email is listed in Sandbox mail,
  the app's sandbox email client: emails are sent there, never to a real inbox.
- **The right person to write to, found and checked:** when the brief rates the company a fit,
  the main agent hands it to the Lead Finder, a third agent that asks Hunter.io for the company's
  decision-makers, checks each one's role on the web and moves to the next when the web doesn't
  confirm it. Code accepts a contact only with a quote naming them from a page about the company.
  A leads card shows the person, the source and a masked address, and the Emailer then writes to
  them. A weak fit spends no lookup; without a verified contact, A-SDR asks for an address.
- **Who SSI competes with, and how it wins:** ask about competitors (or click the Gymshark starter
  card) and the main agent hands the brief to the Competitor Analyst, a fourth agent that runs its
  own web searches and writes a battlecard: up to three firms likely to compete with SSI for the
  work, facts on each with their sources, and "how SSI wins" points based on SSI's public profile.
  Code checks every quote against the page it cites and that it names the firm, and keeps only
  win points that cite SSI's profile. The main agent can then have the Emailer open on one of
  those points; the email never names a competitor.
- **Follow-ups on a timer:** ask A-SDR to follow up later ("in 3 days", "Monday 9am") and it sets
  a timer, shown in your local time. When it's due, a bell next to "Connected" (and a toast, if the
  page is open) lets anyone run it: the main agent picks the work back up in the same chat, and
  the Emailer writes a short follow-up that refers back to the first email. The Formlabs starter
  card sets a 2-minute one, so the whole loop fits in one visit. A timer runs only when someone
  clicks Run, once, under the usual limits.
- **Emails beyond the first touch:** the Emailer writes any sales email the main agent asks for
  (a follow-up or a meeting request, for example), with the same code checks.
- **A recorded run, one click away:** "Watch a recorded run", right below the starter cards,
  opens a real multi-turn chat (research, a battlecard, the decision-maker, an email, follow-up
  questions and a follow-up email on a timer) that plays back in about a minute without
  spending budget, the agents taking their turns on the graph as it goes. It is pinned on top
  of the chat list, read-only, and offered whenever a live run is refused or fails on our side
  (budget, daily caps, a busy
  gateway).
- **Safe with web content:** search results reach the agent framed as untrusted text; planted
  instructions are ignored, and the page carrying them isn't cited (one of the live evals in
  `backend/evals/`).
- **Runs that survive a refresh:** each run happens on the server and every step is saved, so
  reloading the page, or opening the chat on another screen, replays it and keeps following.
- **Shared chat history:** a sidebar lists every visitor's chats.
- **Fair use built in:** per-browser and per-network run limits, a daily cap and a budget floor
  keep the live demo running for everyone.
- **No login, no frozen screen:** the app explains its own cold start while the backend wakes up.
- **Secrets stay server-side:** every key lives in host settings, logs redact them, and a
  secret-scan script checks the repo and its full history.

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
