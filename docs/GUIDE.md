# Docs guide (read this first)

Routes you to the **minimum** set of docs a task needs. Don't read every doc; pick from the map.

**Humans:** start with [vision.md](vision.md), then [tracker.md](tracker.md).

## Doc map

| Doc | What's in it | Read when |
|---|---|---|
| [rubric.md](rubric.md) | Scoring rubric, event rules, pre-submit checklist | Writing or reviewing any plan; before calling a feature done; before submitting |
| [hackathon.md](hackathon.md) | Event facts: dates, tools, LiteLLM, deploy, platform limits, submission | Env vars, hosting, timeouts, long-running work, deadlines, submitting |
| [vision.md](vision.md) | What A-SDR is, who it's for, capabilities, principles, non-goals | Any product or feature question; before designing an agent |
| [workflow.md](workflow.md) | Task sizing, planning, independent review, definition of done, parallel work, doc upkeep | Starting any non-trivial task; spawning a reviewer; working in parallel |
| [ui.md](ui.md) | UI and presentation principles; theme (TBD) | Any UI work |
| [tracker.md](tracker.md) | Timebox, cut order, phases, tasks, who is on what | Start and end of medium and large tasks; deciding what to cut |
| [decisions.md](decisions.md) | Decision log and open questions | Before reopening a settled question; when making a decision |
| [agent-design.md](agent-design.md) | Research-backed rules for effective agents: architecture, orchestration, prompts, tools, critics, memory, serverless, security, agent UX, evals. Sources in [agent-design-sources.md](agent-design-sources.md) | Designing, prompting, building or reviewing any agent or flow (§0 at minimum) |
| [agents/README.md](agents/README.md) | Agent roster; one contract doc per agent | Building, changing or calling an agent |
| [agents/_template.md](agents/_template.md) | Template for a new agent doc | Creating an agent doc |
| [plans/](plans/README.md) | Dated specs and plans | Implementing or reviewing a planned feature |
| [official/](official/) | The organizers' own material (kickoff slides PDF). Summarized in hackathon.md and rubric.md | Only to verify a fact. The Read tool can't render PDFs here (no poppler), so view them in the built-in browser |

Planned, not written yet: `architecture.md` (after the tech round), one `agents/<agent>.md` per agent (when work on it starts).

## Quick routes

- **Build a new agent:** workflow.md §2–4 → agent-design.md (§0 + the sections it touches) → agents/_template.md → vision.md (its row) → rubric.md checklist.
- **Change an existing agent:** agents/X.md (plus the docs of the agents it talks to).
- **UI bug or polish:** ui.md (plus the agent doc if it's an agent's view).
- **Deploy, env var, timeout, 504:** hackathon.md.
- **"Are we ready to submit?":** rubric.md (checklist) → hackathon.md (submission).
- **"Should we do X?":** decisions.md first; it may already be settled or open.

## Doc conventions

- One topic per file. Each fact lives in one place; elsewhere, link to it.
- Agent docs are the **contracts between agents** (inputs, outputs, tools, handoffs). Change the doc in the same change as the interface.
- Keep docs short and scannable. Mark unknowns `TBD` rather than guessing.
- The repo is public and judges may read it: no secrets, no internal SSI data, and keep the tone professional.
