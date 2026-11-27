# How we work

Mandatory for every Claude Code session. **CLAUDE.md is canonical** for task sizing and the independent review protocol; this doc adds the mechanics around them.

## 1. Task sizing

See CLAUDE.md, "How we work". When unsure between two sizes, pick the larger. A skill's own trigger (e.g. "always brainstorm before creative work") never overrides the sizing rule.

## 2. Planning, review and approval

**Medium task (plan mode)**
1. Enter plan mode and write the plan to the plan file Claude Code provides (plan mode is otherwise read-only).
2. Spawn the independent reviewer (CLAUDE.md protocol; template in §3) on that plan file's path.
3. Revise the plan for valid findings; tell the owner what was applied, what was rejected, and why.
4. Exiting plan mode is the owner's approval.
5. First implementation step: save the approved plan as `docs/plans/YYYY-MM-DD-<slug>.md`.

**Large or risky task (brainstorming)**
1. `/superpowers:brainstorming` → spec saved as `docs/plans/YYYY-MM-DD-<slug>-design.md`.
2. Its plan step → plan saved as `docs/plans/YYYY-MM-DD-<slug>.md`.
3. Independent review of the spec and plan → revise → report to the owner.
4. Owner approves **before** any execution. Decline a skill's offer to start executing until then.

A skill's built-in self-review is useful but never replaces the independent review.

**Every plan states:** the goal; which rubric criteria it serves and how judges will *see* it; acceptance checks on the deployed app; steps; risks and fallbacks; docs to update. A new agent's plan also covers its contract ([agents/_template.md](agents/_template.md)).

## 3. Reviewer prompt template

Use exactly this, filled in. Nothing else goes in the prompt (CLAUDE.md lists what is banned).

```
You are an independent expert reviewer.
Review: <path(s)>
Owner's request, verbatim (only if the plan answers one): """<...>"""
Read CLAUDE.md and docs/GUIDE.md, then any docs or code you need. Form your own view.
Report mistakes, pitfalls, rubric/rule violations, simplifications and improvements,
each with severity (blocker/major/minor), location, evidence and a concrete fix.
Do not edit files.
```

Evaluate the findings with `superpowers:receiving-code-review`.

## 4. Building an agent

1. Brainstorm → plan → independent review → owner approval.
2. Run `/anthropic-skills:prompt-engineer` to create the agent's personality and system prompt.
3. Create `docs/agents/<agent>.md` from the template and add it to the roster.
4. Implement it as part of a working flow (main agent → subagent → check step), with its steps visible in the UI from the start.
5. Verify end to end on the **deployed** URL in a private window.
6. Polish (UI states, copy, speed), then mark it done in the tracker.

**Only then start the next agent.**

## 5. Definition of done

- Works end to end on the production URL in a private window, with no login (D-007).
- Agent steps, handoffs and checks are visible in the UI.
- Loading, empty, error and success states are designed; no raw errors or frozen screens.
- Loops capped; long runs stay within host limits; secrets stay server-side.
- Every **[F]** item in the [rubric checklist](rubric.md#pre-submit-compliance-checklist) passes.
- Agent doc, tracker and decisions updated.

## 6. Parallel development

- **Claims live on `main`:** commit the tracker claim (`doing` + session name) to `main` *before* branching, so other worktrees see it. Edit tracker.md only on `main`, to avoid merge conflicts. Alternatively, the owner assigns tasks.
- **One writer per set of files.** Parallel sessions use separate git worktrees/branches and merge often.
- **Contracts first:** when two pieces meet (agent ↔ agent, agent ↔ UI), update the agent doc's interface **before** parallel implementation.
- Good parallel work: UI shell and theme, infra and deploy, shared memory or tooling, docs, polish of finished agents. **Not** a second new agent before the current one meets the definition of done.
- `main` must always deploy cleanly.

## 7. Safety and secrets

- Accept Edits mode (event rule); plan mode is fine for planning. Humans review diffs. Enforcing this through project settings is decided at repo setup (T-006).
- Only the entrant builds (event: "build on your own").
- **The LiteLLM budget is $25 in total, with no refills,** and development shares it with weeks of judging. Use the cheap model (Haiku) for development and tests where possible, keep live test runs small, and never leave live loops running.
- Never commit `.env*`, keys or tokens. Third-party API keys (scraping, image, email) follow the same rules as the LiteLLM key.
- Only public or made-up data, including in tests, seeds and screenshots.

## 8. Keeping docs useful

- Start of task: read [GUIDE.md](GUIDE.md) and only the docs it points to.
- End of a medium or large task: update [tracker.md](tracker.md); update the agent doc if an interface changed; add to [decisions.md](decisions.md) if you settled something worth remembering (with the *why*).
- Link instead of duplicating facts. Keep CLAUDE.md lean; depth goes in `docs/`.

## 9. Deadlines and the production freeze

- Timeboxes and the cut order are in [tracker.md](tracker.md#timebox-pkt).
- Deploy a minimal live app early on day 1, to remove deployment risk.
- The URL is shared and submitted only at the end (D-010); keep the 2-hour buffer before the deadline.
- **Deploy only from the public repo.** The filter requires a "public GitHub repo that matches the app".
- **Production freeze after the final submission.** Judges use the live URL for weeks; a push to the deployed branch changes what they score and can look like post-deadline work. Only critical fixes the owner approves, ideally cleared with the organizers first. A separate production branch can enforce this (decide at repo setup).
- Until winners are announced (mid-December): check the LiteLLM budget and third-party credits/trials weekly.
