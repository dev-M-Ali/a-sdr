# A-SDR agent reference design (proposed)

> **Background research; a proposed input to the M1 plan (owner queue O-10). Not binding:** [decisions.md](../decisions.md) and [engineering.md](../engineering.md) override it. Some statements predate later decisions (e.g. D-009 shared memory, two models, the $25 budget). Its flow order predates D-033, which puts the main agent and web search first, then the Emailer with an in-app outbox (D-034), then the Lead Finder.


**Status:** proposed, not approved (OQ-12). **Date:** 2026-11-27.

This is an input to the M1 plan, not a plan to execute. It applies the rules in [agent-design.md](agent-design.md) to [vision.md](../vision.md) and the agent order in [roadmap.md](../roadmap.md#milestones). Each flow still goes through the normal plan → independent review → owner approval ([workflow.md](../workflow.md#2-planning-review-and-approval)).

## Flow skeleton (every flow)

1. **Input:** the user's goal or a starter card. The main agent refuses requests outside A-SDR's scope.
2. **Plan:** one LLM call produces a JSON plan (steps, agent, objective, input refs, budget).
   - Code validates it and the UI shows it.
   - The plan's choices change execution: segments, which leads, which pages.
3. **Execution:** code runs the stages as a state machine ([agent-design §9](agent-design.md#9-running-agents-on-vercel-execution-streaming-retries-cost)).
4. **Specialists:** each works within a small capped tool loop and writes an artifact plus a short summary.
5. **Checks:** a code gate, then a fresh-context check or critic, with at most 2 revisions (3 critic passes). Per-check results are shown even on pass.
6. **Objective check** (after flow 1): does the whole deliverable answer the original request?
7. **Output:** deliverables render as the real thing, with sources. Anything outward waits behind an approval gate.

## Flows, per the roadmap's agent order (D-003: one at a time)

| Flow | Agents | Check that can send work back |
|---|---|---|
| 1 | Main agent → Email Scraper (lead finder) | Lead-qualification check; rejected leads trigger a capped refine search |
| 2 | + Emailer | Email code gate + critic |
| 3+ | Competitor Analyst → Campaign Strategist → Social Media Creator | Claim-quote check; rubric critic; objective check |

## Agents

| Agent | Pattern | Reads | Writes | Check | Rubric value |
|---|---|---|---|---|---|
| Main agent | Plan-then-execute, orchestrated by code; owns the chat | User goal, memory docs | Plan, final summary | Plan validated by code; objective check | Completeness (visible planning, delegation) |
| Email Scraper | Code calls the lead API with LLM-chosen parameters; model chooses up to 1–2 refines and which pages to read | ICP, plan step | Lead records (refs + summary) | Code: ICP rules, required fields. LLM: fit judged from page evidence, `insufficient_evidence` allowed | Completeness (real tool use, a loop); Business value |
| Emailer | Prompt chain → evaluator-optimizer; parallel across leads | Brand voice, ICP, offer, lead facts | Email draft + `claims[]` | Code gate + critic (below) | Business value; Completeness |
| Competitor Analyst | Parallel page reading → one synthesizer | Competitor list, extracted facts | Battlecard | Claim-quote check + one style round | Business value; Creativity |
| Campaign Strategist | Single writer, runs last | Other artifacts by reference | SOSTAC plan | Rubric critic + objective check | Business value; Completeness |
| Social Media Creator | Chain + shared critic | Plan, brand voice | Post drafts | Same claim pipeline as emails | Presentation; Business value |

**Page reading** is a tool-less extraction call used inside specialists, not a separate roster agent:
- **Input:** one fetched page. Links come from a code-built, same-domain list, at most 3–5 pages per lead.
- **Text cap:** about 8–10k tokens per page.
- **Output:** schema-validated facts, each with a verbatim quote. Invalid output is dropped.

## Lead-qualification check (flow 1)

- **Code:** ICP rules (industry, size, region), required fields (website present), dedupe.
- **LLM (fresh context, effort `medium`):** for each lead, judge fit against the ICP using the extracted facts and quotes.
  - Output: `explanation` (short), then `verdict: qualified | rejected | insufficient_evidence`, then `evidence: [{fact, quote, source_url}]`.
- **Send back:** if too few leads qualify, the lead finder refines its search (at most 1–2 refines, cached), naming the rejection reasons.
- **Shown:** each lead's verdict, its evidence quotes and the rejected-lead reasons ("12 found, 7 qualified, 5 rejected: 3 outside the region, 2 no website").

## Email critic (flow 2)

- **Writer output:** `{subject, body, claims: [{id, text, source_url, quote}]}`. Only claimed facts may appear in the body.
- **Code gate** (deterministic only):
  - schema;
  - ≤ about 100 words (owner's call);
  - no placeholders;
  - links from the allow-list only;
  - banned-phrase list;
  - every `source_url` fetched in this run;
  - every `quote` a fuzzy substring of that page;
  - every number in the body present in the sources or the product facts.
- **Critic** (fresh context: email, claims, source snippets, checklist):
  - per claim: `supported`, `unsupported`, `contradicted` or `insufficient_evidence`;
  - a sweep for unlisted facts and names;
  - yes/no checks: exactly one low-friction CTA; hook tied to evidence; no overclaiming; pain linked to the offer; tone fits the role.
- **Critic output:**
  - `explanation` (short);
  - then `verdict: pass | revise`;
  - then `issues: [{severity: blocking | minor, span, problem, fix}]`.
- **Revision:** only the blocking issues go back, and only those spans are edited.
- **Stop:** pass, 2 revisions, repeated issues, or the deadline guard. At the cap, strip unsupported claims and label the email.

## Run record (blackboard)

**First submission:** two tables, `run(id, visitor_id, goal, plan, state jsonb, status, tokens_used, model, created_at)` and `event(run_id, seq, type, payload)`.

**Later** (when memory writes and workspaces arrive, per OQ-7 and OQ-11):
```
workspace(id, seed_version, expires_at)
memory_doc(workspace_id, kind, content, version, updated_by)    kind: company_profile | icp | brand_voice | competitor_brief | campaign_plan
step(id, run_id, agent, brief, reads[kind@version], artifact_id, verdict, tokens, ms, model)
artifact(id, run_id, type, content, status: draft | approved | rejected, based_on)
```

**Public vs private:**
- `event.payload` holds only typed, allow-listed fields: step, agent, status, summary, error class and a friendly message.
- Raw provider errors and request details go to server logs only, redacted ([agent-design §10](agent-design.md#10-security-untrusted-content-and-outward-actions)).

## Brief template (code, filled by the main agent)

- objective;
- shared decisions (offer, ICP, tone, banned claims);
- input refs, which code resolves into the call;
- output schema;
- allowed tools and guidance;
- boundaries;
- budget (steps, tool calls, tokens, effort);
- done criteria.

## Default budgets (tune with evals)

| Cap | Value |
|---|---|
| Model steps per specialist | ≤8 |
| Paid lead-API refines | ≤1–2, cached |
| Revisions | ≤2 (≤3 critic passes) |
| Consecutive tool errors | 3, then a "needs input" state |
| Parallel LLM calls per run | 2–3, plus a global cap on concurrent live runs |
| Request deadline | Start a call only if the remaining time ≥ its timeout + 15 s (Hobby hard limit: 300 s) |
| Per LLM call | 60–90 s timeout; explicit `max_tokens` sized for thinking; effort per agent |
| Per run | Token budget derived from the spend cap |
| Live runs | Global daily cap, env-flag kill switch; per-IP limit after flow 1; recorded-run fallback |

## Latency and cost estimates

Arithmetic at 10–30 s per call. Replace with measurements from the [gateway test](../hackathon.md#gateway-test-results).

| Flow (live N) | LLM calls | Rough wall time | Main levers |
|---|---|---|---|
| 1: leads + qualification (N = 5) | Plan 1 + search 1 + refines 0–2 + per lead (page choice 1, reading 1–3, verdict 1), 2–3 in parallel: about 12–25 | 1–3 min | Low effort for reading; N = 5; stream each verdict as it lands |
| 2: emails (N = 3) | Per lead: writer + critic, + 0–2 × (writer + critic) = 2–6; leads in parallel: about 6–18 | 1–3 min | Effort; stream each email when it passes |

Tokens per run come from the gateway test (item 8). The per-run budget is roughly (remaining spend cap − eval reserve) ÷ expected live runs until mid-December.

## What judges see

1. Plan card.
2. Agent lanes.
3. Handoff cards (the real brief).
4. Tool-call cards.
5. Check or critic card: per-check results, verdicts, and a diff when a revision happens.
6. Deliverable with inline sources.
7. Approval gate (for outward actions).

All of it is built from the typed event stream. A labelled recorded run that contains a genuine revision is the instant first view and the fallback.
