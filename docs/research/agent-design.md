# Building effective agents: research and rules

> **Background research. Not binding:** [decisions.md](../decisions.md) and [engineering.md](../engineering.md) override it. Some statements predate later decisions (e.g. D-009 shared memory, two models, the $25 budget).

**Status:** research, 2026-11-27. **Research findings plus proposed defaults.** Nothing here overrides an owner decision; proposals that would change one are listed in §14 (OQ-12).

**Related docs.**
- Evidence and source list: [agent-design-sources.md](agent-design-sources.md). Keys like `[BEA]` point there.
- Proposed A-SDR design that applies these rules: [reference-design.md](reference-design.md).
- Gateway test checklist: [hackathon.md](../hackathon.md#first-test-call-checklist).

**How to use it.** Read §0 before any agent work, then the sections your task touches. Fast-moving facts (model behaviour, LiteLLM, Vercel, free tiers) were checked on 2026-11-26/27. Re-check them, and test them through our own gateway.

---

## 0. The rules that matter most

1. **Every flow shows real orchestration**, and judges can see it:
   - an orchestrator whose plan changes what runs;
   - a specialist that makes at least one genuine model-chosen tool step;
   - a fresh-context critic that can send work back.

   Each agent earns its place through its own context, tools or security role. (Rubric: Completeness.)
2. **Code owns the control flow; the LLM owns judgment.** Workflows by default; model-driven loops only where steps can't be predicted. `[BEA] [12F]`
3. **Split agents by context boundary, not by job title. Research can run in parallel, but each artifact has one writer.** Multi-agent runs cost 3–10× the tokens of a single agent. `[MAWHEN] [COG]`
4. **Every subagent gets a complete brief:**
   - objective;
   - decisions already made;
   - inputs (code loads them into the call);
   - output schema;
   - tools;
   - boundaries;
   - budget;
   - done criteria.

   **It returns an artifact by reference, and the UI shows that artifact directly,** not the orchestrator's paraphrase. `[MARS] [LC-BENCH]`
5. **Context is a budget.** Give each call the smallest high-signal context: stable prefix first, variable data last. `[CTX] [ROT]`
6. **Keep system prompts short:** about 10–15 hard rules (our heuristic), each with its reason. Enforce hard limits in code. **A persona sets voice, not competence.** `[CLAUDE-PROMPT] [IFSCALE] [PERSONA]`
7. **Give each agent a few workflow-shaped tools.** Describe each as if to a new hire, return high-signal results, and write errors that say what to do next. `[TOOLS] [SWEAGENT]`
8. **Validate every structured output in code. Write to the strictest model surface** (§4):
   - no sampling parameters;
   - no prefill;
   - no forced `tool_choice`;
   - no output field named `reasoning`;
   - `max_tokens` sized for thinking;
   - handle refusal and `length`. `[OAI-FC] [CLAUDE-API]`
9. **A critic needs an outside signal:** sources, code checks or a rubric. It gets a fresh context, gives pass/fail per check, names exact fixes, and allows at most 2 revisions (3 critic passes). `[SELFCORR] [REWARDHACK]`
10. **Ground every claim about a real person or company** in a fetched source with a quote; otherwise abstain. `[CLAUDE-HALL] [COVE]`
11. **Cap everything:**
    - steps, revisions and tokens;
    - time per call, kept inside the request deadline;
    - concurrency, per run and globally.

    Retry at one layer only. `[12F] [OWASP]`
12. **Treat web content as untrusted.**
    - Agents that read pages have no tools.
    - Links the model may choose come only from code-built allow-lists.
    - Outward actions need a human click and an allow-listed or sandbox recipient. `[PIPATTERNS] [TRIFECTA]`
13. **Public events are typed and redacted.** Raw provider errors and request details stay in server-only logs (hard rule: Secrets).
14. **Show the work:** plan, steps, tool calls, handoffs, verdicts and sources. Show a summary with drill-down, not a wall of logs. `[BEA] [NNG] [HAX]`
15. **Start a small eval set on day one,** within an eval budget, and read traces after every change. `[EVALS] [JUDGE]`

### What to build when (proposed)

*Working core first, then stretch* (hard rule: Working core first). Flow 1 is the roadmap's M1: main agent → Email Scraper → lead-qualification check.

| First submission | Before the final submission | Skip unless evidence says otherwise |
|---|---|---|
| Plan validated in code, visible, and its choices change execution | Persisted, replayable event log; labelled recorded run with a genuine revision | Vector DB, embeddings |
| Brief template; output schemas validated in code | Continue endpoint, only if measured runs pass ~150 s (§9) | Durable-execution frameworks |
| One specialist with a genuine model-chosen tool step | Objective-level check across agents (§7) | MCP servers |
| Code gate + fresh-context critic, results shown even on pass | Memory writes with versions; memory panel (§8) | Debate or voting agents |
| Caps, call timeouts inside the deadline, `max_tokens` for thinking | Per-visitor workspaces + Reset (per OQ-11) | Numeric confidence scores |
| Strictest-surface API use; errors classified (budget = fatal) | Per-IP limiter, BotID, global concurrency semaphore | |
| Typed, redacted events streamed to agent lanes | Evals grown to ~10 per flow; critic calibration set | |
| Tool-less page reading; allow-listed links; SSRF filter library | Prompt-caching tuning | |
| Runs keyed to an anonymous visitor cookie; memory read-only | | |
| Global daily cap; env-flag kill switch; out-of-scope requests refused | | |
| Outward actions draft-only (when a flow has them) | | |
| 3–5 eval cases with stored outputs | | |

---

## 1. Architecture: workflows first, agent loops where needed

- **Definitions** `[BEA]`:
  - A *workflow* runs LLMs and tools through predefined code paths.
  - An *agent* is an LLM that decides its own steps in a loop.
  - Workflows are predictable and cheap; agents trade latency, cost and compounding errors for flexibility.
  - Start with the simplest thing that works.
- **Pick the pattern per sub-problem** `[BEA]`:

| Pattern | Use when | A-SDR example |
|---|---|---|
| Prompt chaining | Fixed subtasks, with code checks between steps | Draft email → code gate → critic |
| Routing | Inputs fall into distinct categories | Main agent picks the flow; refuses out-of-scope requests |
| Parallelization (sectioning) | Independent parts | One page-reading call per competitor or lead |
| Orchestrator-workers | Subtasks can't be known in advance | The plan decides segments, leads and specialists |
| Evaluator-optimizer | Clear criteria, and revision measurably helps | Lead-qualification check; email critic |
| Autonomous agent | Step count is unpredictable | Small capped tool loops inside a specialist |

- **Who runs the show** `[OAI-AGENTS]`:
  - *Agents-as-tools:* a manager LLM calls specialists as tools.
  - *Handoffs:* the specialist takes over the conversation.
  - *Orchestration by code:* structured output, chaining, parallel gather, an evaluator loop.
  - OpenAI recommends mixing them.
  - **(Proposed)** For A-SDR: **plan-then-execute, orchestrated by code.** The main agent owns the chat and makes the plan; code runs it; specialists never talk to the user.
  - The plan must make real choices that change execution (segments, which leads, which pages). Otherwise the plan card is theater.
- **What goes where** `[12F]`:
  - *Code:* sequencing, validation, parallelism, budgets, rule checks, tool execution, persistence, anything outward.
  - *LLM:* intent → plan, synthesis, writing, judgment.
- **Resumable state machine** `[12F] [MARS]`:
  - Execution state lives with business state.
  - Steps can be paused and resumed.
  - A human approval is a pause.
  - Resume from checkpoints rather than restarting; errors compound.
- **Frameworks are optional.** Hidden prompts hurt debugging, so start with direct API calls `[BEA]`. Pin library versions; the AI SDK's agent APIs change between majors `[AISDK]`.

## 2. Multi-agent orchestration

**When multiple agents pay off** `[MAWHEN] [MARS]`:
- Three reasons only:
  - context that would otherwise get polluted;
  - independent parallel work;
  - specialization (a focused prompt and tools).
- "Outside these situations, the coordination costs typically exceed the benefits."
- Cost: 3–10× the tokens of a single agent; about 15× chat.

**Don't split by type of work** `[MAWHEN]`. Planner → implementer → tester → reviewer chains spend more tokens on coordination than on work. A-SDR's specialists qualify because each has its own tools and sources, and the critic has a separate context by design (§7). Don't add agents just to look orchestrated: judges read the repo.

**Evidence:**
- **Anthropic's research system** beat a single agent by 90.2% (internal, read-heavy task). Token usage explained 80% of the variance `[MARS]`.
- **The largest controlled study** (180 configurations) `[SCALE]`:
  - Centralized multi-agent: +80.9% on parallelizable tasks.
  - All multi-agent variants: −39% to −70% on sequential planning.
  - Error amplification: 17.2× with independent agents vs 4.4× with a validating orchestrator.
  - **So use a central orchestrator, and parallelize only independent work.**

**Reads in parallel, writes single-threaded** `[COG] [LC-MA]`:
- Parallel writers make conflicting implicit decisions.
- Extra agents should contribute intelligence (research, review), not actions.
- Every brief carries the same shared decisions (offer, ICP, tone).

**Briefs** `[MARS]`:
- Vague briefs caused duplicated work and drift. Use the rule-4 fields.
- Scale effort to the request:
  - simple lookup: 1 agent, 3–10 tool calls;
  - comparison: 2–4 subagents.
- Anthropic runs 3–5 subagents at once; our rate limits suggest 2–3 (§9).

**Returns** `[MARS] [LC-BENCH]`:
- Store artifacts outside the conversation and return a reference plus a short summary.
- A supervisor paraphrasing specialist replies caused most errors in LangChain's benchmark. Passing replies through verbatim gave a "nearly 50%" improvement.

**Why multi-agent systems fail** (MAST, 1,600+ traces) `[MAST]`:
- By category: about 44% system design, 32% inter-agent misalignment, 23.5% verification.
- Top modes: step repetition (15.7%), reasoning-action mismatch (13.2%), unaware of termination (12.4%), disobeying the task spec (11.8%).
- Prompt and role fixes helped only modestly. A final check against the high-level objective added +15.6% task success.

**Tracing:**
- The best automated method finds the failing agent 53.5% of the time but the decisive *step* only 14.2% `[WHOWHEN]`.
- Record every step (agent, brief, tools, tokens, verdict). The public UI view is built from a typed, redacted subset (§10).

**Loop caps** `[12F] [AISDK]`:
- Cap steps, iterations and consecutive errors (stop after 3 and escalate).
- In the AI SDK, `ToolLoopAgent` stops after 20 steps, but `generateText`/`streamText` stop after one step unless you set `stopWhen`. Always set it explicitly.
- An uncapped writer↔critic ping-pong is step repetition, MAST's top failure mode.

## 3. Context engineering

- **Smaller is better** `[ROT] [LOST]`:
  - All 18 models tested got worse as input grew. One distractor hurt.
  - A focused ~300-token prompt beat the full 113k-token one.
  - Models use the start and end of the context best.
- **Send the full spec up front.** Spreading a task across turns cut performance by 39% on average `[MULTITURN]`. Each subagent call gets one complete brief.
- **Preload small, stable context** (profile, ICP, voice). **Fetch large or variable data with tools**, keeping references so compressed content can be restored `[CTX] [MANUS]`.
- **A stable prefix caches** `[MANUS] [CLAUDE-API] [LITELLM]`:
  - Order: tools → system prompt → variable data.
  - No timestamps at the top; serialize JSON deterministically; keep the tool list fixed.
  - Minimum cacheable prefix:
    - 512 tokens: Sonnet 5.5;
    - 1,024: Sonnet 5 and 4.x;
    - 2,048: Opus 4.7;
    - 4,096: Opus 4.5/4.6 and Haiku 4.5.

    Shorter prefixes are silently not cached.
  - TTL is 5 minutes. Writes cost 1.25× input; reads about 0.1×. Caching a one-off call costs more.
  - LiteLLM passes `cache_control` through; check the cached-token usage fields.
  - The savings come mostly *within* a run; judge visits hit a cold cache.
- **Keep tool errors in context; don't carry wrong conclusions forward.** Restart subagents from a clean brief, not a long, possibly poisoned history `[MANUS]`.
- **Restate the plan at the end of context.** This fights drift over long loops, and the plan is also what the UI shows `[MANUS]`.
- **Vary phrasing in repetitive loops** (20 leads in a row) to avoid copy ruts `[MANUS]`.

## 4. System prompts, personas and model behaviour

**System prompts** `[CTX] [CLAUDE-PROMPT] [OAI-PG]`:
- **Right altitude:** heuristics with reasons, not if-else trees and not vague goals. Start minimal; add a rule only for an observed failure.
- **Give the reason behind each rule.** Claude generalizes from it.
- **Use sections** (XML tags or headers): role, objective, context, approach, tools, grounding, voice, output, examples.
- **State scope explicitly** ("for every lead"). Sonnet 5 doesn't generalize an instruction from one item to the rest.
- **Use calm, positive wording.** Caps-lock MUST makes recent models over-trigger.
- **Agentic reminders:** keep going until done, use tools rather than guess, plan between calls. These added about 20% on SWE-bench for GPT-4.1 (vendor number).
  - Set stop criteria and a tool budget.
  - Give an escape hatch (`unknown` or ask).
  - Ask for parallel calls when calls are independent.
- **Remove contradictions.** Models waste effort reconciling them or follow the last one.
- **Fewer rules are followed better** `[IFSCALE]`:
  - ManyIFEval: the chance of meeting every constraint falls steadily from 1 to 10 instructions.
  - IFScale: the best model followed 68% of 500; failures were mostly omissions, with a primacy bias.
  - Hence the ~10–15-rule heuristic, with the most important rules first.

**Personas** `[PERSONA]`:
- 162 roles on 2,410 questions: no accuracy gain ("largely random").
- Expert personas didn't reliably help on GPQA or MMLU-Pro; out-of-domain experts caused refusals.
- One 2026 study: personas improved alignment but cut MMLU accuracy (68.0% vs 71.6%).
- **A personality is one or two role sentences plus a short voice section** (tone, priorities, quality bar). No backstory or fake credentials.

**Examples:**
- Use 2–5 diverse, canonical examples, labelled illustrative.
- Models copy surface features, so state each behaviour as a rule too and ask for varied phrasing `[OAI-PG] [MANUS]`.

**Grounding** `[CLAUDE-HALL]`:
- Explicitly allow "not found in sources"; this "can drastically reduce false information".
- Quote, then claim; retract any claim without a quote.
- Keep facts and inferences in separate fields.
- Never invent emails, titles, metrics or news.

**Model behaviour to design for** (verified in Claude docs, 2026-11-27) `[CLAUDE-API]`. `LITELLM_MODEL` is an alias the organizers control. It may move to a newer model during judging, while our production is frozen (D-006). Code for the strictest surface:
- **No `temperature`, `top_p` or `top_k`.** API version 2026-10-21 rejects them on every model (400). Get variety from the prompt.
- **No assistant prefill.** Claude 4.6 and later return a 400.
- **No forced `tool_choice`** (§6).
- **No request for reasoning in the output.** Several 5.x models may *refuse* (`reasoning_extraction`, HTTP 200, stop reason `refusal`), and the refusal is billed. A typical trigger is a field named `reasoning`, `thinking` or `trace`. Ask for a short explanation or evidence quotes instead, and change the prompt rather than retrying.
- **Refusals can arrive mid-stream.** Treat streamed text as provisional until the stream ends cleanly; on a refusal, discard the partial output and show a friendly state.
- **Thinking is on by default** on Sonnet 5.5 and Opus 5.5. `thinking: {type: "disabled"}` returns a 400. To get less thinking, **lower the effort**; Sonnet 5.5 also accepts `{type: "between_tools"}` at effort high or below. Prompting the model to "think less" is unreliable.
- **Effort:**
  - Levels: `low` / `medium` / `high` / `xhigh` / `max`, set in `output_config.effort`.
  - Default: `high` on Sonnet 5.5, `medium` on Opus 5.5.
  - **(Proposed)** `low` for page reading and extraction, `medium` for critics and qualification; raise the writer only if evals show a gain.
  - **If the gateway can't set effort:** try passing `output_config` via `extra_body`. Failing that, run fewer leads live and lean on the recorded run.
- **Thinking tokens are billed as output and count toward `max_tokens`.** LiteLLM's default of 4096 can be used up. Size `max_tokens` for thinking, and treat `finish_reason: "length"` as a failure.
- **Tool loops must return thinking blocks unmodified** (otherwise a 400). Echo each assistant message exactly as the gateway returned it; never rebuild it from `content` + `tool_calls`, or trim history mid-loop.
- **Log the response's `model` on every call** (server log). Fall back to the recorded run after repeated 400s.

**Prompts are code:**
- One file per agent (e.g. `prompts/<agent>.md`), reviewed like code.
- Re-run that agent's evals on each prompt change and whenever the gateway's model changes.

**Specialist system-prompt skeleton (proposed).** Static, in this order:
1. `<role>`: who it serves and what great looks like.
2. `<objective>`: what "done" means.
3. `<context>`: stable, cacheable background.
4. `<approach>`: 5–10 heuristics, each with its reason.
5. `<tools>`: when to use each tool; budget; stop criteria; escape hatch.
6. `<grounding>`: sources only; quote, then claim; "not found" is allowed.
7. `<voice>`: the personality, phrased positively.
8. `<output_format>`: the schema, including `sources` and `open_questions`.
9. `<examples>`: 2–3 diverse, illustrative.
10. `<final_check>`: 3–5 self-checks that mirror the critic.

The brief and the data go in the user message.

**With `/anthropic-skills:prompt-engineer` (D-004) (proposed; OQ-12).** Give the skill this skeleton and these constraints as input: about 10–15 rules, reasons instead of caps, no backstory, the strictest-surface rules, and hard limits enforced in code.

## 5. Tools

**Design** `[TOOLS] [BEA] [SWEAGENT]`:
- **Few tools, each covering a whole workflow** (`leads_search` searches, filters and trims), not one per endpoint.
- **Namespaced names** (`leads_search`, `web_read_page`; only `[a-zA-Z0-9_-]`).
- **Describe each as if to a new hire** (3–4+ sentences). Cover:
  - what it does, and when and when not to use it;
  - what each parameter means;
  - what it doesn't return;
  - how it differs from similar tools.

  Anthropic calls the description "by far the most important factor".
- **Make mistakes hard:**
  - Unambiguous parameter names (`company_website_url`) and enums.
  - Don't make the model fill in values code already knows.
  - Anthropic's SWE-bench agent kept getting relative paths wrong; requiring absolute paths fixed it `[BEA]`.
- **Return high-signal results:**
  - Names and short refs (`L1`), not UUIDs. An optional concise/detailed format; concise used about a third of the tokens.
  - Truncate, and *say so* along with how to narrow the search.
  - SWE-agent: a 100-line viewer beat 30 lines and the full file (18.0% / 14.3% / 12.7%).
  - Longer tool responses cut retrieval accuracy by 7–91% `[LONGFUNC]`.
- **Errors steer:** "No results for 'B2B SaaS' in Lahore; Maps categories are physical business types; try 'software company'", not "Error 400".
- **Guardrails inside the tool:** validate inputs and check outputs. SWE-agent's edit linter added 3 points.
- **Keep about 3–7 tools per agent.** Accuracy falls as the count grows; there's no reliable threshold for current models `[LONGFUNC]`.

**Who calls the tool** `[12F]`:
- **Code calls it when the step always happens:** the LLM produces validated parameters, code calls the API, and the LLM interprets the result.
- **The model calls it when the choice is genuinely open.** Example: choosing which of a lead's own pages to read from a code-built list (§10), or whether to refine a search.
  - Cap these loops at about 4–8 steps.
  - Cap refines on paid APIs at 1–2, and cache the queries (OQ-3).

**If native tool calling fails through the gateway:** use JSON-action prompting (`{"tool","args"}` or `{"final"}`), validated against a schema union and re-asked once. Keep it behind the same interface.

**MCP:** not worth it here (proposed). One codebase with one consumer is simpler with in-process tools `[TOOLS]`.

**Example tool definition (proposed shape):**
```json
{"type":"function","function":{
 "name":"leads_search_places",
 "description":"Find NEW prospect businesses for one business type in one city via the lead-data API. Use it to build a lead list; do not use it to research a company you already have (use web_read_page). Returns up to max_results public listings, each with lead_ref (pass it to other lead tools), name, website, city area, rating and review count. Works best with concrete categories such as 'dental clinic'. If zero results, broaden the category or area; do not repeat the same query.",
 "parameters":{"type":"object","additionalProperties":false,
  "required":["business_type","location","max_results","require_website"],
  "properties":{
   "business_type":{"type":"string","description":"Category only, no city, e.g. 'dental clinic'"},
   "location":{"type":"string","description":"'City, Country', e.g. 'Lahore, Pakistan'"},
   "max_results":{"type":"integer","enum":[5,10,20],"description":"Default 10"},
   "require_website":{"type":"boolean","description":"true drops listings without a website"}}}}}
```
The tool returns "10 of 37 shown; narrow business_type for more", then one line per lead. Full records stay on the server, keyed by `lead_ref`.

## 6. Structured outputs and the LiteLLM gateway

- **Use `response_format` (JSON schema) for final answers and tools for actions;** avoid prompt-only JSON. **Validate in code** (Zod/Pydantic), re-ask once with the error, then fail visibly `[OAI-FC] [12F]`.
- **Claude's schema subset** `[CLAUDE-API]`. These return a 400:
  - `minimum`/`maximum`/`multipleOf`, `minLength`/`maxLength`;
  - `oneOf` (use `anyOf`), `not`, recursion, external `$ref`;
  - `minItems` above 1;
  - `additionalProperties` other than `false`.

  Use enums or descriptions, and enforce limits in code. Native structured outputs work with tools and streaming; test that through the gateway.
- **Evidence before verdict** `[SPEAK]`:
  - Models fill fields in order. In one study, answer-first ordering hurt accuracy; rebuttals found no harm with fair prompts.
  - Put a short `evidence`/`explanation` field before `verdict` (not named `reasoning`, §4).
  - Current models think first by default, so a separate "prose, then JSON" call isn't needed.
- **Gateway gotchas** (LiteLLM docs, source and issues, Sep–Nov 2026) `[LITELLM]`:
  - **Forced tool use fails.** `tool_choice: "required"` maps to `any`, and a named function to `tool`; both return a 400 on Sonnet 5.5, Opus 5.5, Fable 5.1/5.2 and Mythos 5.1/5.2 `[CLAUDE-API]`. **Use `auto` plus instructions**, and handle "no tool called" in code.
  - **`strict: true` is silently dropped** on the way to Anthropic (#51230, open). Validate yourself.
  - **`response_format`** is native on Sonnet 4.5 and later. Elsewhere it falls back to a synthetic `json_tool_call` the model may skip (still open on Vertex: #53521, #53478).
  - **The default `max_tokens` is 4096,** which truncates output once thinking is included. Always set it.
  - **`drop_params`** silently removes unsupported parameters; without it you get an error.
  - **Every tool call needs a tool result in history.**
  - **Streamed tool arguments** had a parse bug, fixed 7 Nov 2026; behaviour depends on the organizers' version.
  - Only the [gateway test](../hackathon.md#first-test-call-checklist) settles any of this.

## 7. Verification: critics, judges and grounding

- **A critic needs an outside signal** `[SELFCORR] [CRITIC]`:
  - Self-correction with no outside input made reasoning worse (GPT-4 on GSM8K: 95.5 → 91.5 → 89.0).
  - Tool results, sources and code checks are what make critique work.
  - Style critique without a signal helps a little; fact critique without sources doesn't.
- **Locating the error is the hard part** `[SELFCORR] [SELFREF]`:
  - Default critics say "looks good" (94% of the time in one study).
  - Specific, located feedback wins: **name the span, problem and fix.**
- **Fresh context:** the critic sees the artifact, its sources and the rubric, never the writer's conversation. With a shared context, judge scores rose while human scores stalled `[REWARDHACK]`.
- **Self-preference:**
  - Judges pass their own failed outputs more than 50% more often on objective rubric items `[SELFPREF]`.
  - With one model, rely on outside evidence, deterministic checks, narrow yes/no questions and fresh context.
- **Code checks first** `[EVALS] [JUDGE]`:
  - Schema, length, placeholders, link allow-list, banned phrases, "the quote is in the fetched page": all free and certain.
  - The code gate stays strictly deterministic; anything needing judgment goes to the critic.
- **Pass/fail per check, each with a one-line reason,** not a 1–5 overall score `[JUDGE]`:
  - Offer `insufficient_evidence` / unknown; it cuts invented verdicts `[EVALS]`.
  - Only *blocking* issues trigger a revision.
- **Verify claim by claim** `[COVE] [CLAUDE-HALL]`:
  - Split the output into atomic claims and check each against its source.
  - Checking without the draft in view avoids copying its errors (CoVe: 60.8 → 71.4).
  - The writer outputs `claims[]` with `source_url` and a verbatim `quote`, which code can check.
- **Rounds** `[SELFREF] [MAST]`:
  - Most of the gain comes in round 1.
  - Stop on pass, after 2 revisions, or when issues repeat.
  - At the cap, strip unsupported claims in code and label the output. Never ship an unverified fact.
- **Final objective-level check** against the original request (MAST: +15.6%).
- **Debate is not verification.** Majority voting explains most of debate's gains `[JUDGE]`.
- **Make the check visible even when it passes:**
  - Show the per-check results ("7 claims checked, 1 removed") and code-gate rejections.
  - Make sure the recorded run contains a genuine revision.
  - Never inject fake failures. The rubric scores a check that "can send work back", and judges only score what they see.
- **Measure the critic:** run a set with injected errors and report true-positive and true-negative rates separately.

## 8. Memory and shared state

- **Four kinds** `[MEM]`:
  - *Semantic:* profile, ICP, voice, competitor facts.
  - *Episodic:* past runs; approved or rejected outputs as examples.
  - *Procedural:* prompts and code.
  - *Working:* one call's context.
- **At our scale, put memory in the prompt whole; no vector DB in v0** (proposed; vision.md says "vector DBs or similar"; OQ-12):
  - Anthropic: a knowledge base under about 200k tokens can simply be included `[CR]`.
  - Long context beats RAG on accuracy when cost allows `[LCvsRAG]`.
  - Mem0's own benchmark has full context first on accuracy `[MEM]`.
- **Give each agent only the documents it needs** (§3).
- **Use a blackboard, not chat transcripts:** a run record holds the brief, plan, artifacts and events. Agents read artifacts by reference `[MARS]`.
- **Each memory document has one writer** (concurrent rewrites lose updates) `[MEM]`:
  - Keep a `version`.
  - Record `based_on: kind@version` so stale work can be flagged.
- **Save only durable, explicit facts** `[MEM]`:
  - No instructions or sensitive personal data; the newest fact wins.
  - Inject memory in delimiters, as advisory.
  - Vercel has no background jobs, so write at the end of a run and show the write.
- **Scraped content is never memory.** Memory-injection attacks landed 98% of injected records using queries alone `[MINJA]`.
- **Make memory visible and editable.** Agents never rewrite their own prompts `[MEM]`.
- **Never keep memory in process:** Vercel loses it between requests.
- **Free-tier traps for a demo that must live until mid-December:**
  - **Neon Postgres:** 1 GB free; scales to zero (a cold start, not a pause); has pgvector.
  - **Supabase:** free projects **pause after 7 days of inactivity**.
  - **Upstash Redis:** 250 MB, 500k commands a month; databases are archived after a long period of inactivity (FAQ: at least 30 days).
  - **Embeddings, if ever needed:** Upstash Vector has built-in models. The gateway serves `/embeddings` only if the organizers configured a model.

## 9. Running agents on Vercel: execution, streaming, retries, cost

General host limits: [hackathon.md](../hackathon.md#platform-limits). The research adds (verified) `[VERCEL]`:
- **The 300 s Hobby limit can't be raised,** and streamed time counts toward it.
- Streamed responses are exempt from the 4.5 MB limit.
- **Exceeding a Hobby usage limit disables that feature for 30 days.** That would end the demo mid-judging.
- Fluid compute can reuse instances, so in-memory state may *seem* to persist in testing.

**Execution model (proposed):**
- **First submission:** one streamed request per run.
  - The deadline guard starts an LLM call only if the remaining time is at least its timeout plus 15 s. Otherwise it ends the run gracefully with partial results and a clear message.
  - Equivalently: per-call timeout = min(90 s, remaining − 15 s).
- **Later, only if measured runs pass ~150 s:**
  - idempotent steps keyed by `(runId, step)`;
  - a persisted event log;
  - a `continue` endpoint the client calls.

  Replaying the log also makes refresh safe `[12F]`.
- Durable-execution services (Vercel Workflows, Inngest and others) only if that proves fragile.

**Streaming:**
- Send an event at least every 5–10 s: idle connections close, and the UI must never look frozen.
- *TypeScript:* AI SDK typed data parts, where reusing an `id` updates a card. `stop()` only disconnects; a real cancel needs an endpoint `[AISDK]`.
- *Python:* `StreamingResponse` with SSE.

**Retries and errors** `[OPENAI-NODE] [LITELLM]`:
- Retry at **one layer**, in our code. Set the `openai` SDK's `maxRetries: 0`; otherwise it retries 429s, including a budget-exceeded 429.
- Classify each error:
  - **rate limit:** backoff with jitter, honour `retry-after`;
  - **budget exceeded** (400 or 429): fatal, switch to the recorded run;
  - **400 for an unsupported parameter:** fatal, log it.
- **Per-call timeout:** 60–90 s, bounded by the deadline guard. The SDK default is 10 minutes.
- **Concurrency is limited per key, not per run.** Allow 2–3 parallel calls in a run, plus a global cap on concurrent live runs (e.g. a Redis semaphore). When busy, offer the recorded run.

**Cost** `[OWASP]`:
- In code:
  - caps on agents, revisions and `max_tokens`;
  - a per-run token budget of roughly (remaining spend cap − eval reserve) ÷ expected live runs until mid-December;
  - cached prefixes (§3) and cached tool results;
  - extracted page text capped at about 8–10k tokens, cached by URL.
- **Recorded run:**
  - Seeded and replayed instantly next to "Run live"; it saves budget and is the fallback.
  - Label it "Recorded run, <date>"; never fake live timing.
  - Keep "Run live" prominent, and show a banner on any automatic fallback.
  - Seed data is made up or masked (OQ-3).

**Latency:**
- Rough arithmetic, at 10–30 s per call: a 3-lead email flow with critic loops is about 13–25 calls, roughly 1–4 minutes.
- Per-flow estimates are in the [reference design](reference-design.md#latency-and-cost-estimates). Replace them with measurements.
- "A full run in about a minute" won't hold live at default effort. Levers:
  - lower effort for readers and critics;
  - 3 leads live;
  - stream each result as soon as it passes, so the first appears within about 30 s.

## 10. Security: untrusted content and outward actions

**What's actually at risk here.** With public or made-up data only and no secrets in prompts, there's little private data to exfiltrate. The real risks:
1. **Integrity:** injected text, false claims or links ending up in outputs.
2. **Abuse:** the app used as a spam relay.
3. **Budget burn.**
4. **Secrets leaking** through logs or error messages.

Prompt injection is unsolved and detectors miss attacks, so mitigate by design `[PIPATTERNS] [CAMEL] [TRIFECTA] [OWASP]`:
- **Tool-less readers.** Page reading is a call with no tools that returns schema-validated facts with quotes; invalid output is dropped.
  - Validation narrows what passes, but free-text fields can still carry injected text. So no downstream agent has outward tools, and the critic checks claims against quotes.
- **Plan before reading:** the plan is fixed before untrusted data arrives.
- **Links:** the model may choose pages only from a **code-built list**:
  - same registrable domain as the website the lead API returned;
  - GET only, query strings stripped;
  - 3–5 pages per lead.

  Never URLs found inside page text. Don't render remote images in model output.
- **Fetcher:** use an off-the-shelf SSRF filter library (private, loopback and metadata IPs, re-checked on redirects), with a 10 s timeout and a size cap. Vercel Hobby has no private network, so the impact is low, but the library is cheap.
- **Outward actions:**
  - Sending happens only after a click, checked on the server against the stored draft hash, with an idempotency key.
  - On a no-login app *anyone* can click Approve, so **the recipient allow-list or sandbox is the control that matters** (OQ-1, OQ-2).
  - Client-side approvals can be forged unless held server-side `[AISDK] [OAI-AGENTS]`.
- **Public events vs server logs (hard rule: Secrets):**
  - The event log shown to visitors holds only typed, allow-listed fields (step, agent, status, summary, error class and a friendly message).
  - Raw provider errors, headers, the base URL, any masked `sk-` value and budget figures go only to server logs, redacted.
  - Before each deploy, scan stored event payloads for `sk-` and the base URL.
- **Budget defences:**
  - The main agent **refuses out-of-scope requests** instead of planning arbitrary work on our key.
  - Global daily cap; env-flag kill switch; input length caps.
  - After flow 1: per-IP limiter (Vercel WAF has 1 rule on Hobby, or Upstash Ratelimit) and BotID.
- **No shared mutable state between visitors.** Key runs to an anonymous visitor cookie and keep memory read-only until OQ-11 is decided `[OWASP]`.
- **Tool permissions are enforced in code, not prompts.** Secrets never enter prompts.

## 11. UX: making agent work visible and trusted

- **Show the plan** `[SMASH] [MAGUI]`. Users want to steer it; in one study they edited plans to add preferences.
  - **(Proposed)** Starter cards auto-run with the plan visible and Stop/Edit, rather than an approval click before any work.
  - Ask for approval only for vague requests or outward actions.
- **No bare spinners** `[NNG]`:
  - A live checklist of named steps (verb + object + constraint: "Reading Acme's careers page for sales-hiring signals").
  - Waits over about 10 s need visible steps.
- **A lane per agent** (queued / working / done / failed, with elapsed time), plus:
  - **handoff cards** showing the real brief;
  - **tool-call cards**, collapsed by default;
  - **critic cards** (per-check pass/fail with reasons, the verdict, a v1 → v2 diff; shown even on pass).
- **Summary first, cleaned-up detail on click.** Never raw JSON or logs `[MAGUI] [NNG]`.
- **Show actions and evidence, not imitation "thoughts":** reasoning displays can be after-the-fact stories, and "I'm thinking…" copy inflates trust `[NNG]`.
- **Citations next to claims, linked to the exact page.** A judge who clicks a dead or wrong one stops trusting everything.
- **Gate by risk.** Approvals on low-risk steps feel excessive `[MAGUI]`. Make correction cheap: inline edit, "revise with instruction", re-run from a step `[HAX]`.
- **Explain why each output exists** (the trigger or ICP rule behind it) `[HAX] [PAIR]`.
- **Confidence as High / Med / Low** with what to do about it, not percentages `[PAIR]`.
- **Partial success:** list what worked and name the failing tool `[SMASH]`.
- **Onboarding:** one line on what it does, 3 broad starter cards and a one-line limitation `[NNG] [HAX]`.
- **Pace:** first activity under 1 s; streamed text; the first useful result early (§9).
- **Anti-patterns:**
  - a black box;
  - a wall of logs;
  - orchestration theater (fake handoffs, a plan that changes nothing, a replay passed off as live);
  - approval fatigue;
  - binary error banners.

## 12. Output quality for sales work (business value)

Evidence here is mostly vendor-published and correlational: direction, not targets.

**Cold email** `[GONG] [INSTANTLY] [SIGNALFIRE] [TC11X]`:
- At most about 100 words in 3–4 sentences, with a short subject naming the prospect's priority.
- **Lead with a real, dated, sourced trigger, not a pitch.** Pitching was associated with up to 57% fewer replies.
- One low-friction interest CTA ("Worth a look?").
- Name-swap personalization gets deleted. **Invented facts** destroy credibility; early AI SDR customers reported hallucinations. If a fact can't be sourced, drop it.
- Sequences: 3–5 steps, each with a new angle.

**Restraint** `[SAASTR] [GMAIL]`:
- "12 high-fit leads with evidence", not "1,000 sent".
- AI SDRs "scale what works; they don't fix what's broken". Real deployments ran weeks in draft mode with human review.
- Gmail: spam complaints under 0.1%; bulk senders need DMARC and one-click unsubscribe.

**Compliance** `[CANSPAM]`:
- CAN-SPAM has no B2B exemption: accurate headers and subject, a postal address, and opt-out within 10 business days.
- Real sends from a public demo: OQ-2. Personal data: OQ-3.

**Competitor analysis as a battlecard:**
- quick dismiss;
- why we win, with proof;
- where they're honestly stronger;
- "landmine" questions;
- objection → counterpoint;
- pricing;
- dated, sourced news.

**Campaign plan in SOSTAC shape, with numbers:**
- situation;
- a quantified objective;
- segment × message strategy;
- channels and cadence;
- timeline;
- KPIs and an A/B test;
- budget and assumptions.

**Buyer sentiment:** obvious AI outreach puts off a meaningful share of buyers. Output should read as researched and human-reviewed.

## 13. Evals: a minimal real setup

- **Evals spend the same capped key.** Keep an eval reserve (§9), and:
  - run only the changed agent's cases;
  - store outputs so code assertions re-run for free;
  - stop at a set share of the cap.
- **Start with 3–5 cases per flow and grow toward 10, then 20–50 from real failures** `[EVALS]`. Use public or made-up companies, and include:
  - at least one hard case (no recent news, conflicting sources, a company outside the ICP that should be rejected);
  - one adversarial case (an injected instruction in a page).
- **The code assertions are the production gate's own functions,** run as a script before each deploy `[JUDGE]`.
- **After flow 1:**
  - one "would a salesperson send this as is?" pass/fail judge, checked against about 20 owner labels;
  - the critic calibration set (§7).
- **Track:** pass at round 0/1/2, revisions used, tokens and latency per run.
- **Read traces after each significant change;** turn each failure into a case `[JUDGE]`.
- **Grade the outcome, not the path** `[EVALS]`. Write the rubric after reading outputs: criteria drift as you grade `[JUDGE]`.

## 14. Inputs to open decisions

These are inputs only; the owner decides ([decisions.md](../decisions.md)).

**Proposals that change earlier choices** (OQ-12):
- **No vector DB in v0** (§8). vision.md says "vector DBs or similar".
- **D-004:** give the system-prompt skeleton and constraints to `/anthropic-skills:prompt-engineer` as input (§4).
- **Plan-then-execute, orchestrated by code;** the main agent owns the chat (§1).
- **Starter cards auto-run** with the plan visible (§11).
- **A labelled recorded run** as the fallback and instant first view (§9).
- **The build tiers in §0 and the [reference design](reference-design.md).** Page reading there is a tool-less step inside specialists, not a new roster agent.

**Open questions:**
- **OQ-2 (sending):** draft-first plus an allow-listed or sandbox recipient. On a no-login app, the recipient control matters more than the approval click (§10).
- **OQ-3 (lead data):** cap paid refines and cache queries (§5). Seed data made up or masked (§9).
- **OQ-5 (tool calling):** the [gateway test](../hackathon.md#first-test-call-checklist). Code-driven tool use and the JSON-action fallback sit behind one interface (§5).
- **OQ-7 (memory store):** JSON documents in Postgres (Neon) or Redis (Upstash); avoid free tiers that pause (§8).
- **OQ-8 (angle):** visible claim-by-claim verification is a ready-made "trust layer" (§7, §11).
- **OQ-10 (budget):** derive the per-run budget, eval reserve and live caps from the spend cap. Mind Vercel's 30-day lockout (§9).
- **OQ-11 (state):** visitor-cookie runs and read-only memory now; per-visitor workspaces with Reset later (§10).
- **Stack (M0):** both stacks work. TypeScript has AI SDK streaming parts and tool approval; Python has FastAPI SSE. Choose by build speed, and pin versions.

**Limits of this research:**
- Several numbers are vendors' internal results (Anthropic +90.2%, OpenAI +20%, LangChain "nearly 50%").
- Sales benchmarks are vendor-published.
- Tool-count and format studies used older models.
- LiteLLM behaviour depends on the organizers' version.
- The latency figures are arithmetic, not measurements.
