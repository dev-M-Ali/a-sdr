# Engineering rules (binding)

How A-SDR's agents are built. These rules are **decided** (D-014). Each section links to the evidence in [research/agent-design.md](research/agent-design.md); read it only when you need to know why. The research's remaining proposals were settled by D-040. To change a rule, log a decision first.

## Orchestration
Evidence: [research §1–2](research/agent-design.md#1-architecture-workflows-first-agent-loops-where-needed)

1. **Every flow shows real orchestration that judges can see** (from M2 on; M1 builds the main agent and its shared tools first, D-033): a main agent whose plan changes what runs and hands typed jobs to specialists (D-047, D-049).
2. **Star topology: the orchestrator calls subagents as tools (D-018).** The main agent owns the chat, states its plan first (shown in the UI), then calls subagents as tools, one Pydantic AI agent each, revising as results come in. Subagents never call each other, never know about each other and never talk to the user. A subagent that lacks input returns it in a `gaps` field of its output (what it needs and why, never which agent should supply it); the orchestrator fills the gap or ignores it, then re-calls. The plan must make real choices (segments, which leads, which pages), or it is theater.
3. **The LLM chooses; code limits.** Code: caps and budgets (see Caps), validation, parallelism, rule checks, tool execution, persistence, anything outward. LLM: intent → plan, which subagent to call next, synthesis, writing, judgment.
4. **Split agents by context boundary (own tools, sources or a separate check context), not by job title.** Don't add agents to look orchestrated: judges read the repo.
5. **Reads in parallel, writes single-threaded:** each artifact has one writer.
6. **Every subagent gets a complete brief:** objective; decisions already made (offer, ICP, tone); input refs that code loads into the call; output schema; tools; boundaries; budget; done criteria.
7. **Artifacts by reference.** A specialist stores its artifact and returns a ref plus a short summary; the UI shows the artifact itself, never the orchestrator's paraphrase.
8. **Subagents serve their whole domain (D-055).** Build each for its domain (an emailing agent, not a cold-emailing agent), optimised for the core cases; code keeps the safety guards (gates, caps, allow-lists), not rules that only restrict purpose. The main agent's scope and tools are described by what they can do, not by fixed flows (D-054).

## Models and context
Evidence: [research §3–4](research/agent-design.md#3-context-engineering)

- **Two models (D-027):** the main agent runs on `claude-sonnet-5-5`; every subagent, critics included, defaults to `claude-haiku` and moves to Sonnet only when traces or evals show Haiku is too weak. A move re-runs that agent's evals and is recorded in its doc.
- **Models are picked by env var, never hard-coded in an agent (D-032):** the main agent uses `main_agent_model()`; each subagent gets its own optional `model_<agent>` setting in `app/config.py` and calls `subagent_model(settings.model_<agent>)`, which falls back to `MODEL_SUBAGENTS`. List each new variable in `.env.example`.
- **Each agent sets its own `max_tokens` and effort** on its Pydantic AI agent, sized for its job; `llm.py`'s per-model defaults are only a fallback. So switching a subagent's model never silently changes its budget, and a long Sonnet call is streamed rather than left to the 90 s timeout.
- Log the response's `model` on every call (server log).
- **Context is a budget:** the smallest high-signal context per call; stable prefix first (tools → system prompt → variable data), no timestamps at the top, deterministic JSON.
- Restart a subagent from a clean brief rather than a long, possibly wrong history.

## Gateway and API rules

**Status: verified on 2026-11-28** by the [gateway test](hackathon.md#gateway-test-results), except the rules marked *(docs)*, which come from Anthropic's docs. Evidence: [research §4, §6](research/agent-design.md#6-structured-outputs-and-the-litellm-gateway)

- **Call the gateway only in the Anthropic format** (`<LITELLM_BASE_URL>/messages`), through Pydantic AI's `AnthropicModel` (D-015). Never use the OpenAI-format endpoint for agent calls: OpenAI-format clients lose Sonnet 5.5's thinking blocks.
- No forced `tool_choice` (`any` or a named tool): Sonnet 5.5 returns a 400. Use `auto` plus instructions, and handle "no tool called" in code.
- Set `output_config.effort` on every call. Lower thinking by lowering effort, not by prompting. Never send `thinking: disabled` (a 400 on Sonnet 5.5).
- Always set `max_tokens`, sized for thinking (thinking counts toward it). Treat `stop_reason: "max_tokens"` as a failure.
- In tool loops, send each assistant message back **exactly as returned**, thinking blocks included; never rebuild, edit or trim history mid-loop. A damaged thinking block fails **silently**: the model thinks again at several times the cost. Every tool call gets a tool result, all in one message.
- **JSON output is not guaranteed through the gateway**: on Sonnet 5.5, `output_config.format` can return the JSON inside a ```` ```json ```` fence, and on Haiku it failed validation outright. So **structured output goes through Pydantic AI's output tool (D-030)**, which `app/llm.py`'s model profiles make the default. Pydantic AI **validates it with Pydantic** and re-asks once with the error; then fail visibly. Stay inside Claude's schema subset (no `minimum`/`maximum`, `minLength`/`maxLength`, `oneOf`, recursion, `minItems` > 1; `additionalProperties: false`).
- No `temperature`, `top_p` or `top_k`, and no assistant prefill *(docs)*.
- No output field named `reasoning`, `thinking` or `trace` (models may refuse) *(docs)*. Use `explanation` or `evidence`, placed **before** `verdict`.
- Check `stop_reason` for `refusal` before reading the content. Refusals can arrive mid-stream, so treat streamed text as provisional until the stream ends cleanly *(docs)*.

## Tools
Evidence: [research §5](research/agent-design.md#5-tools)

- 3–7 workflow-shaped tools per agent, namespaced (`leads_search`, `web_read_page`), each described as if to a new hire: what it does, when not to use it, what each parameter means, what it doesn't return.
- Unambiguous parameter names and enums; never make the model fill in what code already knows.
- Return high-signal, truncated results and say how to narrow. Errors say what to do next.
- **Code calls the tool when the step always happens; the model calls it only for open choices** (which pages to read, whether to refine). Cap those loops.
- If native tool calling fails through the gateway: JSON-action prompting behind the same interface.

## Checks and critics
Evidence: [research §7](research/agent-design.md#7-verification-critics-judges-and-grounding)

- **A deterministic code gate first** (schema, length, placeholders, link allow-list, banned phrases, quote found in the fetched page).
- **Then a critic with an outside signal** (sources, code results or a rubric) and a **fresh context**: the artifact, its sources and the checklist, never the writer's conversation.
- Pass/fail **per check**, each with evidence, then the verdict; `insufficient_evidence` is allowed. Only blocking issues trigger a revision, naming the span, problem and fix.
- **At most 2 revisions** (3 critic passes); also stop when issues repeat. At the cap, strip unsupported claims in code and label the output.
- Show per-check results **even on pass**. Never inject fake failures.

## Grounding
Evidence: [research §4, §7](research/agent-design.md#4-system-prompts-personas-and-model-behaviour)

Every claim about a real person or company has a fetched source and a verbatim quote; otherwise the agent abstains ("not found in sources" is a valid answer). Never invent emails, titles, metrics or news.

## Caps

| Cap | Default |
|---|---|
| Model steps per specialist | ≤ 8 |
| Subagent calls per orchestrator run | ≤ 6, from env `MAX_SUBAGENT_CALLS_PER_RUN` (enforced through Pydantic AI usage limits) |
| Gap rounds per run | ≤ 2, from env `MAX_GAP_ROUNDS_PER_RUN` |
| Paid-API refines (e.g. lead search) | ≤ 1–2, cached |
| Critic revisions | ≤ 2 |
| Consecutive tool errors | 3, then a "needs input" state |
| Parallel LLM calls per run | 2–3, plus a global cap on concurrent live runs |
| Request deadline guard | Start a call only if remaining time ≥ its timeout + 15 s (host limit: [hackathon.md](hackathon.md#platform-limits)) |
| Per LLM call | 60–90 s timeout; explicit `max_tokens` |

Tune with evals and the M0 measurements. Env-configured caps fall back to these defaults when unset and are listed in `.env.example`.

## Retries and errors
Evidence: [research §9](research/agent-design.md#9-running-agents-on-vercel-execution-streaming-retries-cost)

- Retry at **one layer**, in our code; set the SDK's retries to 0.
- Rate limit → backoff with jitter, honour `retry-after` (LiteLLM sends none; it gives the reset time in the 429 body, which `app/llm.py` reads). Budget exceeded → fatal, friendly state. 400 for an unsupported parameter → fatal, logged.
- Stream an event at least every 5–10 s so connections stay open and the UI never looks frozen.

## Security
Evidence: [research §10](research/agent-design.md#10-security-untrusted-content-and-outward-actions)

- **Web content is untrusted.** Page-reading calls have no tools and return schema-validated facts with quotes. Exception: the main agent reads search results directly (framed as untrusted) and keeps its tools; its one outward path, the Emailer, gets only the checked brief and typed fields checked in code, never the main agent's free text (D-049), except its short `instructions` (Exception 4). Exception 2 (D-052): the Lead Finder reads search results with two read-only tools (`leads_lookup`, `web_search`); its only output is a candidate id and a quote that code checks, and every name, title and email comes from Hunter through code. Exception 3 (D-053, edited 2026-11-29): the Competitor Analyst keeps the read-only `web_search`; code checks its facts against their pages and its win points before they are shown or reach an email (D-049). Exception 4 (D-049, M5): the main agent may pass the Emailer a short `instructions` text (≤ 300 characters, its purpose and ask). Risk: a planted page could steer it, and the gate doesn't catch a false claim in words. Code checks it with the gate's text rules and the rival check before the handoff; the Emailer gets it in its own block, as the purpose and ask, never as facts.
- Links the model may choose come only from **code-built allow-lists** (same domain as the lead's website, GET only, 3–5 pages); never URLs found in page text. Fetch through an SSRF filter library, with a timeout and size cap.
- **No email leaves the app** (D-034): "sending" is a send to Sandbox mail: code saves the finished email as an `email` event (the outbox), after the code gate passes (D-049). No tool can send mail. Any future outward action needs a code-enforced allow-list, never a prompt rule.
- **Public events are typed and redacted:** step, agent, status, summary, error class, friendly message. Raw provider errors, headers, the base URL and budget figures go to server logs only. **Never forward the gateway's own responses or stream events to the browser:** the streamed `model` field holds an internal AWS identifier (SSI internal data).
- The main agent refuses out-of-scope requests. Input lengths are capped. Tool permissions are enforced in code, not prompts. Secrets never enter prompts.

## Memory
Evidence: [research §8](research/agent-design.md#8-memory-and-shared-state)

- Never in process (the host keeps nothing between requests).
- One writer per memory document, with a `version`; work records `based_on: kind@version`.
- Save only durable, explicit facts; no instructions or sensitive personal data. **Scraped content is never memory.**
- Memory is shared across visitors (D-009), so inject it in delimiters, as advisory.

## Prompts
Evidence: [research §4](research/agent-design.md#4-system-prompts-personas-and-model-behaviour)

- One prompt file per agent, reviewed like code; re-run that agent's evals on every prompt change.
- `/anthropic-skills:prompt-engineer` (D-004) gets this skeleton and these constraints as input: `<role>`, `<objective>`, `<context>`, `<approach>`, `<tools>`, `<grounding>`, `<voice>`, `<output_format>`, `<examples>`, `<final_check>`; about 10–15 rules, each with its reason; calm wording, no caps-lock MUSTs; no backstory (a persona sets voice, not competence); hard limits enforced in code.
- The brief and data go in the user message.

## Evals
Evidence: [research §13](research/agent-design.md#13-evals-a-minimal-real-setup)

- From the first flow: 3–5 cases per flow, public or made-up data, including one hard case and one adversarial case (an injected instruction in a page).
- Code assertions reuse the production gate's functions and run before each deploy.
- Evals spend the same $25: run only the changed agent's cases, store outputs, cap eval spend.
- Read traces after each significant change; turn each failure into a case.
