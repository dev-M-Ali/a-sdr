# Docs restructure: design

**Date:** 2026-11-27 · **Status:** approved by the owner and applied (2026-11-27) · **Size:** large (cross-cutting)

## TL;DR

The docs are the base for mostly autonomous development, steered by the owner over Remote Control. Today they mix research with rules and owner chores with engineering work, and they repeat the same facts in several places. This restructure:
1. replaces `tracker.md` with a real **roadmap**: an owner queue, plus named milestones whose tasks support parallel sessions;
2. splits `agent-design.md` into a short **binding** `engineering.md` and background **research**. Approving this spec adopts the explicit list in "Adopted by approving this spec";
3. makes `CLAUDE.md` the only full copy of the hard rules, and adds the new working rules: milestone approval, the plan header, the owner queue, and code-quality gates in place of human diff review;
4. removes duplication and trivia, and commits `CLAUDE.md` and `docs/plans/`. Adds `.env*` to `.gitignore` now.

**Rubric criteria served:**
- **Technical execution, directly:** a clean, coherent public repo, with no key-leak path.
- **All five, indirectly:** fewer compounding mistakes during the build.

## High-level flow

```
Session starts → CLAUDE.md (rules, how we work)
              → docs/roadmap.md NOW/NEXT → claim a task
              → docs/GUIDE.md → only the docs that task needs
                 (engineering.md for any agent work; research/ only for evidence)
Task in an approved milestone plan → build → quality gates → slice review → merge
Off-plan or risky → plan → independent review → owner
Needs owner input → owner queue ("blocks: X") → move to unblocked work
```

## Decisions made in brainstorming (owner)

| # | Decision |
|---|---|
| B1 | Development runs through **Remote Control** of a local Claude Code session in **Accept Edits** mode. Never auto or bypass. |
| B2 | Commit `CLAUDE.md` (a repo-level `!CLAUDE.md` overrides the global gitignore) and `docs/plans/`. Worktree and cloud sessions can't see ignored files. |
| B3 | The owner approves **per milestone plan**. Tasks inside an approved plan run without stopping for the owner. Off-plan or risky changes come back. |
| B4 | Every spec or plan **opens with a TL;DR and a high-level flow** (a diagram or ≤10 bullets) before any detail. |
| B5 | Owner work (accounts, keys such as Tavily, decisions) is listed ahead of need in an **owner queue**, with what each item blocks. Product quality comes before keeping owner involvement low. |
| B6 | **No timeline in the docs**, only the deadline (Mon 30 Nov 14:00 PKT). Keep one scope principle: never cut one complete, polished flow. |
| B7 | Approach B: split rules from research. Keep the name `hackathon.md`. |
| B8 | Owner-only rules (individual entry, safe agent settings) move from CLAUDE.md to rubric.md. CLAUDE.md keeps Claude's side of them (see the CLAUDE.md changes). |

## Adopted by approving this spec

These are currently "(proposed)". They become binding in `engineering.md` and are logged as decisions. **Everything not listed here stays proposed, in the owner queue.**

- From OQ-12:
  - plan-then-execute, orchestrated by code, with the main agent owning the chat;
  - the system-prompt skeleton and its constraints are given to `/anthropic-skills:prompt-engineer` as input (D-004 is otherwise unchanged).
- agent-design §0 rules 1–15, which include grounding (vision principle 5).
- Gateway and API rules, tagged *unverified* until the M0 gateway test.
- Default caps (steps, revisions, tool errors, parallel calls, deadline guard, per-call timeout).

**Not adopted; these stay in the owner queue:**
- no vector DB in v0;
- starter cards auto-run;
- recorded-run fallback;
- build tiers;
- reference design as the M1 input;
- per-IP limiter;
- vision principles 4 (approval click before outward actions), 6 and 7, and the proposed non-goals;
- D-006 production freeze.

## Target layout

```
CLAUDE.md            rules + how we work; sole full copy of the hard rules
docs/GUIDE.md        doc map + quick routes
docs/roadmap.md      NEW (replaces tracker.md): NOW/NEXT, owner queue, milestones, current tasks
docs/engineering.md  NEW: binding agent and build rules (~100 lines)
docs/workflow.md     mechanics; sole copy of the Definition of Done and the quality gates
docs/rubric.md       scoring, filter, pre-submit checklist
docs/hackathon.md    LiteLLM, gateway test checklist, host limits, deploy, submission
docs/vision.md       product
docs/ui.md           UI principles + theme
docs/decisions.md    decision log + open-question context
docs/agents/         roster, template, one contract per agent
docs/plans/          specs and plans (now committed)
docs/research/       NEW: agent-design.md, agent-design-sources.md, reference-design.md (background)
```

Stack-specific content (commands, env-var names, code layout) is produced by M0. It updates CLAUDE.md's "Stack at a glance" and "Repo layout" sections, and creates `docs/architecture.md` only if the layout needs more than a few lines.

## File-by-file changes

### `.gitignore`
- **Add:**
  - `.env*` and `!.env.example`;
  - `!CLAUDE.md`;
  - `!.claude/settings.json`, so an owner-approved project settings file can be committed. The global ignore is `.claude/*`, so this negation works.
- **Remove:** `docs/plans`.
- **Keep:** `docs/official/`.
- Normalize line endings.

### `CLAUDE.md`
- **Status line:** replace it with "Start every session at `docs/roadmap.md` (NOW), then `docs/GUIDE.md`". Apply the same entry sequence in GUIDE.md.
- **Rubric summary table:** unchanged.
- **Hard rules** (the only full copy; other docs link to them; **cite them by name, not number**):
  - **Keep:**
    - public or made-up data only;
    - the LiteLLM key stays in server-side env vars only (third-party keys follow the same rule); if it leaks, tell the organizers;
    - no login (D-007);
    - the app stays up, and is deployed only from the public repo;
    - working core first;
    - the $25 budget and 60 requests/min.
  - **Move to rubric.md:** individual entry, safe agent settings.
  - **Add (Claude's side of safe settings):**
    - "Claude Code runs in Accept Edits mode (plan mode for planning).
    - Never change the permission mode or add permission allow rules; propose them to the owner.
    - If a session finds itself in auto or bypass mode, tell the owner."
  - **Add:**
    - "Claude never handles secret values. The owner puts keys in `.env.local` and the host's settings.
    - Code reads them by name; `.env.example` lists the names only."
- **How we work:**
  - **Sizing applies to off-plan work.** A task already specified in an approved milestone plan runs without a new plan.
  - **Off-plan or risky work goes back to planning, then to the owner.** That means anything that:
    - changes a contract in `docs/agents/`;
    - adds a dependency, paid API or external service;
    - touches secrets, permissions or deploy configuration;
    - goes beyond the plan's scope or acceptance checks.
  - **The owner approves per milestone plan** (B3).
  - **Plan header rule** (B4).
  - **Owner queue rule** (B5).
  - **Code-quality gates replace human diff review.** The detail is in workflow.md.
  - "One agent end to end before the next": unchanged.
  - **Docs upkeep** points to the roadmap.
- **Independent review protocol:** kept verbatim.
- **Stack at a glance:** keep the two model names and link to hackathon.md. M0 fills in commands.
- **Repo layout:** the target layout.
- **Owner's general instructions:** proposed first entries, confirmed by approving this spec:
  - The owner steers remotely and makes the major decisions; Claude does most of the development.
  - Batch owner needs into the owner queue, ahead of time, rather than stopping work.
  - Docs quality is critical: keep them true, lean and binding.
  - Best product first: ask the owner to step in whenever that makes the product better.
- **Open decisions list:** removed. One line points to the roadmap's owner queue.
- **Karpathy guidelines:** unchanged.

### `docs/roadmap.md` (new; delete `tracker.md`)
```
Deadline: submissions close Mon 30 Nov 14:00 PKT.
NOW / NEXT / WAITING ON OWNER (one line each)
Owner queue:   ID | Item | Type (decision/action) | Blocks | Status | Details (OQ link, or a short note)
Milestones:    M | Goal | Rubric | Needs (owner IDs) | Status | Plan
Current tasks: ID | Task | Plan section (acceptance check lives there) | Depends on | Touches | Session | Status
Claim rule (details in workflow.md) · Scope principle: never cut one complete, polished flow
```

**Milestones (initial).** Agents are named, in the proposed order; the owner confirms the order (new OQ):
- **M0 Foundation:**
  - stack decision;
  - scaffold with build, typecheck, lint and test runner;
  - CI (GitHub Actions);
  - `.env.example`;
  - LiteLLM client, plus the gateway test (results go into engineering.md's gateway rules);
  - deploy from the repo;
  - smoke-test script against the live URL;
  - production-branch and freeze mechanism (separate branch or Vercel Ignored Build Step);
  - project permission settings proposal (owner queue);
  - UI shell.
- **M1 Main agent + Lead Finder (Email Scraper) + qualification check**, in slices. Each slice is deployed and checked on the live URL:
  - 1a: main agent alone (goal → visible plan → events streamed to the UI). This proves streaming and deploy;
  - 1b: + Lead Finder with one real tool, handoff visible. This proves tool calling through the gateway;
  - 1c: + a check step that can send work back;
  - 1d: polish to the Definition of Done.

  *Why main agent first:* each slice is a working, deployed app. Building the subagent first would leave nothing on screen to verify. The M1 plan may still build 1b's tool standalone first, as a task within the slice.
- **M2:** Emailer + email critic + send tool.
- **M3:** Competitor Analyst (needs a web-search key).
- **M4:** Campaign Strategist.
- **M5:** Social Media Creator (needs the image approach).
- **M6:** Timers.
- **M7:** Submission readiness: README, architecture diagram, slides, rubric checklist.

The proposed order's fallback stays in the new OQ: if OQ-3 or D-008 blocks, start with Competitor Analyst.

**Tasks.** Only the current milestone has tasks. The roadmap holds ID, status, session and touches, and links to the plan section for the acceptance check. Nothing is restated.

**Owner queue (initial).** Each item is owner-side only; the dev work sits in milestones:
- put the LiteLLM values in `.env.local` and in Vercel (T-005);
- stack sign-off (M0 plan);
- budget split (OQ-10);
- theme (T-004);
- differentiating angle (OQ-8);
- demo company (OQ-9);
- agent order (new OQ);
- lead data source + key (OQ-3);
- web-search provider + key, e.g. Tavily;
- dummy sender email + judges' address + SSI delivery check (OQ-2, D-008);
- image approach (OQ-4);
- organizer questions (decisions.md list);
- confirm the registration email is used to submit (T-009);
- accounts: GitHub, Vercel, git config (T-008);
- project permission allowlist: narrow, owner-approved, `defaultMode: acceptEdits`;
- the not-adopted proposals listed above;
- D-006 production freeze.

**Dropped from the tracker:** T-001 and T-011 (done). T-006, T-013, T-014 and T-015 become M0 or M7 tasks or owner items, as above.

### `docs/engineering.md` (new, binding, ~100 lines)
- **Built from:**
  - agent-design §0 rules 1–15, rewritten as decisions without citations; each section has one link to the research for evidence;
  - plus the sections below.
- **No content beyond the "Adopted" list.**

**Contents:**
- **Orchestration:**
  - plan-then-execute, orchestrated by code, with the main agent owning the chat;
  - the plan's choices change what runs;
  - split agents by context boundary;
  - one writer per artifact;
  - complete briefs (the 8 fields);
  - artifacts are passed by reference and shown directly in the UI.
- **Models:**
  - Haiku for extraction and simple steps;
  - Sonnet for planning, writing and critics;
  - change only on eval evidence;
  - log the response's `model` on every call.
- **Gateway and API rules**, each tagged *unverified* until M0 rewrites this section from the test results (hackathon.md holds the checklist; this section holds the resulting rules):
  - no sampling parameters;
  - no prefill;
  - no forced `tool_choice`;
  - no output field named `reasoning`, `thinking` or `trace`;
  - `max_tokens` sized for thinking;
  - echo assistant messages unchanged in tool loops;
  - Claude's JSON-schema subset;
  - mid-stream refusals;
  - validate structured output in code, re-ask once, then fail visibly.
- **Tools:**
  - few, workflow-shaped, 3–7 per agent;
  - descriptions written for a new hire;
  - errors that steer;
  - code calls tools for fixed steps; the model chooses only for open choices.
- **Critics:**
  - an outside signal;
  - fresh context;
  - code gate first;
  - evidence before verdict;
  - `insufficient_evidence` allowed;
  - at most 2 revisions; strip unsupported claims at the cap;
  - visible even on pass;
  - never fake failures.
- **Grounding:** every claim about a real person or company has a fetched source and a quote; otherwise abstain.
- **Caps:**
  - steps per specialist;
  - paid-API refines;
  - revisions;
  - consecutive tool errors;
  - parallel calls per run, plus a global cap on live runs;
  - deadline guard;
  - per-call timeout.

  Excluded: recorded-run and per-IP rows.
- **Retries and errors:** retry at one layer, with SDK retries off; classify errors as rate limit, budget exceeded, or 400.
- **Security:**
  - page readers have no tools;
  - links come only from code-built allow-lists;
  - SSRF filter on fetches;
  - outward actions only to an allow-listed or sandbox recipient (D-008);
  - public events are typed and redacted; raw errors go to server logs only.
- **Memory:**
  - one writer per document, with versions;
  - durable, explicit facts only;
  - scraped content is never memory;
  - never in process.
- **Prompts:**
  - one file per agent, reviewed like code;
  - the skeleton goes to the prompt-engineer skill;
  - about 10–15 rules, each with its reason;
  - a persona sets voice only.
- **Evals:**
  - 3–5 cases per flow, including one hard and one adversarial case;
  - code assertions reuse the gate functions;
  - capped eval spend.

### `docs/research/` (moved)
- **Files:**
  - `agent-design.md` ← `docs/agent-design.md`;
  - `agent-design-sources.md` ← `docs/agent-design-sources.md`;
  - `reference-design.md` ← `docs/plans/2026-11-27-agent-reference-design.md`.
- **Header on each:** "Background research. Not binding: decisions.md and engineering.md override it. Some statements predate later decisions (e.g. D-009 shared memory, two models)." The reference design's header adds "a proposed input to the M1 plan (owner queue)".
- **Edits beyond the headers:**
  - fix relative links (`../agent-design.md` → `agent-design.md`, `../tracker.md` → `../roadmap.md`, `../hackathon.md`, `../vision.md`, `../workflow.md`, and `plans/…` links);
  - replace "hard rule N" with the rule's name.

### `docs/workflow.md`
- **Planning → independent review → owner approval:**
  - per milestone (B3);
  - plans carry the header (B4);
  - the off-plan rule from CLAUDE.md applies.
- **Reviewer prompt template:** unchanged.
- **Building an agent:** link to engineering.md.
- **Definition of done** (the only copy; the rubric's [F] items are linked, not repeated). Add the **quality gates**:
  - build, typecheck, lint and tests pass before every push (CI enforces it);
  - the smoke-test script passes against the live URL after each slice;
  - an independent code review (a fresh subagent per the protocol, or `/code-review`) before each slice merges to `main`;
  - the owner signs off on the live app when a milestone closes.
- **Parallel sessions:**
  - claims are commits to the local `main`, which worktrees share; they are pushed together with real changes, so a claim never triggers a deploy by itself;
  - the Touches column and one writer per area;
  - contracts first;
  - gitignored files (`.env.local`, `docs/official/`) don't exist in new worktrees, so copy `.env.local` when a worktree needs LiteLLM.
- **Deploy and production freeze:** keep the freeze text, still proposed (D-006). Remove the timebox references.
- **Remove:** §7 safety, which duplicates the hard rules.

### `docs/hackathon.md`
- **Remove:**
  - registration details;
  - the key-dates table, except the deadline and "live until winners, ~mid-December";
  - "moved from Sun 29 Nov";
  - crawl detail (one source line stays);
  - sample use cases;
  - "Bring your own idea".
- **Keep:**
  - LiteLLM table and env-var notes;
  - gateway test checklist, with the line "record results here" replaced by "results become engineering.md's gateway rules";
  - host limits;
  - deploy notes;
  - submission fields.
- **Fix links** to `research/agent-design.md`.

### `docs/rubric.md`
- **Remove** "Four must-haves" and "Five rules and guardrails"; keep the "Game over" line.
- **Filter rows:** individual work and safe agent settings get the owner-side detail moved out of CLAUDE.md.
- **Fix links.**

### `docs/decisions.md`
- **Resolved OQs** (1, 2, 11) shrink to one line each.
- **Open OQs** keep their context. OQ-10 states the budget by linking to CLAUDE.md.
- **New OQ for agent order:** the proposed order, why, and the fallback, moved from the tracker.
- **OQ-12:** shrink it to the not-adopted items.
- **Organizer questions:** stay here as the details for their owner-queue item.
- **Log:**
  - D-013: working model v2 (B1, B3–B6, B8);
  - D-014: the adopted list above.

  B2 and B7 stay in this spec only.

### `docs/vision.md`
- Principle 5 loses "(proposed)" (adopted).
- Fix the link `tracker.md` → `roadmap.md`.
- Other "(proposed)" markers stay until their owner-queue items are decided.

### `docs/GUIDE.md`
- Update the map: roadmap, engineering, research.
- Entry sequence: roadmap NOW, then GUIDE.
- Quick routes point to engineering.md.
- Add a note that the `official/` folder and `.env.local` are local-only.
- Drop the tracker.

### `docs/agents/_template.md`, `docs/agents/README.md`, `docs/plans/README.md`, `docs/ui.md`
- Fix links: agent-design → engineering.md, tracker → roadmap.
- plans/README gains the plan header rule (link to CLAUDE.md).

## Acceptance checks

- A scripted check finds no broken relative links in `docs/` and `CLAUDE.md`.
- `grep` finds no reference to `tracker.md`. `agent-design.md` is referenced only under `research/`. No "hard rule <number>" citations remain.
- Each hard rule's full text exists only in CLAUDE.md. Other docs link to it; OQ-10 and the rubric checklist may mention the budget.
- The Definition of Done and the quality gates exist only in workflow.md.
- No timebox remains; the deadline appears in CLAUDE.md and the roadmap.
- `git check-ignore` passes for `.env.local` and `docs/official/x`, and reports nothing for `CLAUDE.md`, `docs/plans/README.md` and `.claude/settings.json`.
- **Fresh-session test:** a fresh subagent, given only "read CLAUDE.md and follow it", correctly names the next task, the docs to read, and what is waiting on the owner.

## Risks

- **Distillation drift:** engineering.md could subtly change a rule. Mitigation: the review compares it with `research/agent-design.md`, and nothing goes in beyond the adopted list.
- **A long owner queue:** the price of B5. It is ordered by what each item blocks.
- **Committed CLAUDE.md and plans are public:** they contain no secrets or internal data, and the tone stays professional.
