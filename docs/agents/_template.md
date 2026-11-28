# <Agent name>

> Copy to `docs/agents/<agent-name>.md`, fill every section, add it to the roster in [README.md](README.md). Keep it current: it is the contract other agents and the UI rely on. Binding design rules: [engineering.md](../engineering.md).

**Status:** planned | building | done  ·  **Last updated:** YYYY-MM-DD  ·  **Plan:** `docs/plans/...`

## Purpose
One or two sentences: what this agent does and why it exists.

## Rubric value
Which criteria it serves (Completeness, Creativity, Technical, Presentation, Business value) and how judges will **see** it.

## Model
Default model and its env var (`MODEL_<AGENT>`, falling back to `MODEL_SUBAGENTS`; D-032), effort and `max_tokens`. Log each model change here, with the eval evidence behind it (D-027).

## Persona and system prompt
Generated with `/anthropic-skills:prompt-engineer`. Summarize the personality here; link the prompt file in the code (path TBD).

## Interface
- **Called by:** who invokes it, and when.
- **Input:** fields, types and an example.
- **Output:** fields, types and an example (the contract consumers depend on).
- **Hands off to:** downstream agents or functions, and what it passes them.

## Tools and APIs
| Tool / API | Purpose | Env var(s) (names only) | Cost / limits |
|---|---|---|---|

## Memory
What it reads from and writes to shared memory.

## Quality check
The critic or verification step: what is checked, by whom, and the maximum number of rounds.

## Guardrails
Loop and round caps; budgets (steps, tokens, time) and effort level; human approval points; data rules (public or made-up only); host time limits.

## Evals
The cases and checks that prove it works ([engineering.md](../engineering.md#evals)): case count, where they live, the code assertions, and any judge.

## UI
What the user sees while it works (steps, handoffs, verdicts) and how its output is rendered.

## Failure modes and fallbacks
| Failure | User sees | Fallback |
|---|---|---|

## End-to-end check
The exact scenario that proves it works on the deployed URL.

## Changelog
- YYYY-MM-DD: created.
