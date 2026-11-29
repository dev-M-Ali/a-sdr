# Agents

Each agent has a contract doc here, created from [_template.md](_template.md) when work on it starts (e.g. `lead-finder.md`). These docs are the **interfaces between agents**: a session building one agent reads the docs of the agents it calls or is called by, not their code.

## Roster

| Agent | Role (one line) | Status | Doc |
|---|---|---|---|
| Main agent (A-SDR) | Talks to the user, plans, delegates to subagents, combines results; uses the shared web search tool. In M1, alone: the prospect deep-dive (D-041) | building | [main-agent.md](main-agent.md) |
| Emailer | Writes a personalized cold email (all fields) from the checked brief; code sends it to Sandbox mail, the in-app sandbox email client; no email leaves the app (D-034) | building | [emailer.md](emailer.md) |
| Lead Finder | Finds a qualified company's decision-maker through Hunter.io, checks them on the web, returns verified contacts; addresses stored true, masked in every response unless `SHOW_FULL_EMAILS` (D-050…D-052) | building | [lead-finder.md](lead-finder.md) |
| Social Media Creator | Creates posts: text plus image(s), no video | planned | TBD |
| Competitor Analyst | Writes a battlecard: SSI's likely competitors for a prospect, sourced facts on each, and "how SSI wins" points; uses the shared web search (D-053) | building | [competitor-analyst.md](competitor-analyst.md) |
| Campaign Strategist | Plans a multi-touch outreach sequence, each touch scheduled with a timer (optional, M8) | planned | TBD |
| Timers *(function, not an agent)* | Schedules a prompt; when due, an in-app notification lets the user run it (D-054) | planned | TBD |

Status values: `planned` · `building` · `done` (meets the [definition of done](../workflow.md#5-definition-of-done)).

Scope of each capability: [vision.md](../vision.md#capabilities).

## Handoff pattern

How the main agent calls every subagent (D-018; code: `backend/app/agents/handoff.py`; first used by the [Emailer](emailer.md)). M3 onwards reuse it.

- **One tool per subagent** on the main agent. Its parameters are the **typed job**: only what the model must choose (for the Emailer: the address, an optional name, the facts to lead with). Code loads everything else the subagent needs (for example the chat's latest checked brief), never the main agent's paraphrase, and never asks the model for what code already knows. One exception: the Emailer's short `instructions` (the email's purpose and ask, ≤ 300 characters), checked in code before the handoff and passed as the purpose, never as facts (D-049).
- **Typed result** (`HandoffResult`): `status: done | needs_input | failed`, `summary` (≤ 200 characters), `ref` (the artifact's `run_history` row id) and `gaps` (what is missing and why, never which agent should supply it). The main agent sees it as short text; on `needs_input` it asks the user or fixes the gap and calls again.
- **`hand_off(...)`** wraps each call:
  - caps per run: `MAX_SUBAGENT_CALLS_PER_RUN` (6) and re-calls after a `needs_input` (`MAX_GAP_ROUNDS_PER_RUN`, 2); over a cap it returns `failed` and runs nothing;
  - the subagent runs with **its own `UsageLimits`** on a fresh usage, so it never eats the main agent's request cap, and that usage is **added to the run's recorded totals**;
  - errors: a budget error ends the run; anything else becomes a `failed` result the main agent reports;
  - public events: `handoff_started {call_id, agent, summary}` and `handoff_finished {call_id, agent, status: ok | needs_input | failed, summary}`.
- **No separate deadline guard:** the main agent's tools, subagent tools included, are withdrawn below 60 s left in the run.
- **Every subagent:** its own `MODEL_<AGENT>` (D-032), `max_tokens` and effort; `StopGuard` turns a `max_tokens` or refusal stop into a failure; prompt from `/anthropic-skills:prompt-engineer` (D-004).
