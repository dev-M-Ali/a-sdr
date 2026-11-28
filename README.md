# A-SDR: Artificial Sales Development Representative

A multi-agent AI web app that does a company's outbound sales and marketing work: it finds leads,
writes personalized cold emails, creates social posts, analyses competitors and plans campaigns,
and shows every agent's steps as it works. Built for SSI's Agent-A-Thon 2026.

> **Status:** in development. The foundation (backend, memory store, UI shell) is in place;
> the agents are being added one at a time, starting with the main agent and live web search,
> then the Emailer with its in-app outbox. The full README, with the architecture diagram,
> comes with the final submission.

## Features

Listed as each one ships (plan: [roadmap](docs/roadmap.md#milestones)).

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
