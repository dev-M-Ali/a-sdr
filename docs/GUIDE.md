# Docs guide

Routes you to the **minimum** set of docs a task needs. Read [roadmap.md](roadmap.md) first (NOW / NEXT), then pick from the map. Don't read every doc.

## Doc map

| Doc | What's in it | Read when |
|---|---|---|
| [roadmap.md](roadmap.md) | NOW/NEXT, owner queue, milestones, current tasks and claims | Every session start; claiming or finishing a task; something needs the owner |
| [engineering.md](engineering.md) | **Binding** rules for building agents: orchestration, models, gateway rules, tools, critics, caps, security, memory, prompts, evals | Any agent, prompt, tool or LLM-call work |
| [workflow.md](workflow.md) | Planning and approval, reviewer template, building an agent, **Definition of done**, parallel sessions, deploy and freeze | Planning; spawning a reviewer; before calling anything done; working in parallel |
| [rubric.md](rubric.md) | Scoring rubric, pass/fail filter, pre-submit checklist | Writing or reviewing a plan; before calling a feature done; before submitting |
| [hackathon.md](hackathon.md) | LiteLLM (models, budget, env vars), gateway test checklist, host limits, deploy notes, submission | Env vars, hosting, timeouts, long-running work, the gateway test, submitting |
| [vision.md](vision.md) | What A-SDR is, who it's for, capabilities, principles, non-goals | Any product or feature question; before designing an agent |
| [ui.md](ui.md) | UI principles, theme, per-screen checklist | Any UI work |
| [decisions.md](decisions.md) | Decision log; context for open questions | Before reopening a settled question; when logging a decision |
| [agents/README.md](agents/README.md) | Agent roster; one contract doc per agent | Building, changing or calling an agent |
| [agents/_template.md](agents/_template.md) | Template for a new agent doc | Creating an agent doc |
| [plans/](plans/README.md) | Dated specs and plans | Implementing or reviewing a planned milestone |
| [research/](research/agent-design.md) | Background research behind engineering.md, its sources, and a proposed reference design. **Not binding** | Only to understand *why* a rule exists, or when a plan needs the evidence |

Local-only, not in git: `docs/official/` (the organizers' kickoff slides; they show the gateway base URL) and `.env.local`. They don't exist in new worktrees or cloud sessions. Open the PDF only to verify a fact; never copy the base URL anywhere (it is a secret). The Read tool can't render it here (no poppler); view it in the built-in browser.

Planned: one `agents/<agent>.md` per agent (when work on it starts); `architecture.md` only if M0's code layout needs more than CLAUDE.md's repo layout.

## Quick routes

- **Start of session:** roadmap.md NOW → claim the task (planning steps need no claim) → its plan section → the docs below for that kind of task.
- **Build a new agent:** the milestone plan → workflow.md §4 → engineering.md → agents/_template.md → vision.md (its capability row).
- **Change an existing agent:** agents/X.md (plus the docs of the agents it talks to) → engineering.md sections it touches.
- **UI bug or polish:** ui.md (plus the agent doc if it's an agent's view).
- **Deploy, env var, timeout, 504:** hackathon.md.
- **Is it done?** workflow.md §5.
- **"Are we ready to submit?":** rubric.md (checklist) → hackathon.md (submission).
- **"Should we do X?":** decisions.md and the owner queue first; it may already be settled or open.

## Doc conventions

- One topic per file. Each fact lives in one place; elsewhere, link to it.
- Agent docs are the **contracts between agents** (inputs, outputs, tools, handoffs). Change the doc in the same change as the interface.
- Keep docs short and scannable. Record only what changes how we build or score; no trivia. Mark unknowns `TBD` rather than guessing.
- The repo is public and judges may read it: no secrets, no internal SSI data, and keep the tone professional.
