# How we work

Mandatory for every Claude Code session. **CLAUDE.md is canonical** for the rules (approval, sizing, the independent review protocol, hard rules); this doc adds the mechanics around them.

## 1. Where work comes from

- **Milestone tasks** come from the approved milestone plan, listed in the [roadmap](roadmap.md#current-milestone-tasks). Build them without a new plan.
- **Off-plan work** (CLAUDE.md defines it) is sized and planned per CLAUDE.md, then goes to the owner.
- **Owner needs** go to the [owner queue](roadmap.md#owner-queue); keep working on whatever isn't blocked.

## 2. Planning, review and approval

**Milestone plan (large: brainstorming)**
1. `/superpowers:brainstorming` → spec saved as `docs/plans/YYYY-MM-DD-<slug>-design.md`.
2. Its plan step → plan saved as `docs/plans/YYYY-MM-DD-<slug>.md`, with the milestone's tasks: each with an acceptance check, dependencies and the area it touches.
3. Independent review of the spec and plan → revise → report to the owner what was applied, what was rejected, and why.
4. Owner approves **before** any execution. Decline a skill's offer to start executing until then.
5. Replace the roadmap's task table with this milestone's task IDs (the previous milestone's rows go; its plan keeps them) and set the milestone to `doing`.

**Off-plan medium task (plan mode)**
1. Enter plan mode and write the plan to the plan file Claude Code provides (plan mode is otherwise read-only).
2. Spawn the independent reviewer (§3) on that file's path; revise for valid findings.
3. Exiting plan mode is the owner's approval.
4. First implementation step: save the approved plan as `docs/plans/YYYY-MM-DD-<slug>.md`.

A skill's built-in self-review is useful but never replaces the independent review.

**Every plan:**
- **opens with a TL;DR and a high-level flow** (a diagram or ≤10 bullets), before any detail;
- states the goal, the rubric criteria it serves and how judges will *see* it;
- lists acceptance checks on the deployed app, steps, risks and fallbacks, owner-queue items it needs, and docs to update;
- for a new agent, covers its contract ([agents/_template.md](agents/_template.md)).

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

The same template reviews code: point `Review:` at the branch diff or the changed files. Evaluate findings with `superpowers:receiving-code-review`.

## 4. Building an agent

1. It is part of a milestone plan (brainstorm → plan → independent review → owner approval).
2. Run `/anthropic-skills:prompt-engineer` with the skeleton and constraints in [engineering.md](engineering.md#prompts).
3. Create `docs/agents/<agent>.md` from the template and add it to the roster.
4. Build it inside a working flow (main agent → subagent; from M2 on, D-033), with its steps visible in the UI from the start, following [engineering.md](engineering.md).
5. Pass the Definition of done (§5), then mark it done in the roadmap.

**Only then start the next agent.**

## 5. Definition of done

This is the only copy. A slice or feature is done when:

**Quality gates**
- Build, typecheck, lint, tests and the secret scan pass locally before every push (no CI, D-029). Commands: [CLAUDE.md](../CLAUDE.md#stack-at-a-glance).
- The smoke-test script passes against the **live** URL after the slice deploys.
- An independent code review (a fresh subagent per §3, or `/code-review`) ran before the slice merged to `main`; valid findings fixed.
- At a milestone's end: the owner signs off on the live app.

**Product**
- Works end to end on the production URL in a private window, with no login (D-007).
- Agent steps, handoffs and checks are visible in the UI.
- Loading, empty, error and success states are designed; no raw errors or frozen screens.
- Loops capped; long runs stay within host limits; secrets stay server-side ([engineering.md](engineering.md)).
- Every **[F]** item in the [rubric checklist](rubric.md#pre-submit-compliance-checklist) passes.

**Docs**
- Agent doc, roadmap and decisions updated.
- The README's Features section lists what the slice shipped, and nothing unbuilt (D-035).

## 6. Parallel sessions

Parallel sessions are allowed (D-023). Each works in its own git worktree and branch. M3 and M4, two new agents, were built in parallel as an exception to the "not a second new agent" rule below (D-023, D-003).

- **Roadmap and decisions on the branch:** each session edits roadmap.md and decisions.md on its own branch, with its session named on its task rows; the merge keeps both sides. When sessions overlap, reserve a block of decision IDs for each so they don't clash.
- **Merge order, agreed up front:** the owner and the sessions agree which branch merges first. A later branch merges `origin/main` into itself and resolves the conflicts there, before its PR. Sessions may touch the same files under that order; after each merge, check that the earlier branch's changes survived (for example, grep for wording it replaced).
- **Contracts first:** when two pieces meet (agent ↔ agent, agent ↔ UI), update the agent doc's interface **before** parallel implementation.
- **Gitignored files don't exist in a new worktree** (`.env.local`, `docs/official/`). The owner copies `.env.local` to the worktree's root when it needs LiteLLM (Claude never handles it); never commit it.
- Good parallel work: UI shell and theme, infra and deploy, shared tooling, docs, polish of finished agents. **Not** a second new agent before the current one meets the Definition of done.
- `main` must always deploy cleanly.

## 7. Deploy and the production freeze

- **Deploy only from the GitHub repo** (filter: "public GitHub repo that matches the app"; it stays private until M9, D-028). Never deploy a local build that isn't pushed.
- The URL is shared and submitted only at the end (D-010).
- **Production freeze after the final submission** (D-006): no pushes to the deployed branch at all, not even critical fixes; the organizers allow none after the deadline. So the app must be stable when we submit. No mechanism: the owner starts every session and starts none after submission (D-023).
- Until winners are announced (mid-December): check the LiteLLM budget and third-party credits weekly.
