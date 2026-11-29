# Competitor Analyst

**Status:** building  ·  **Last updated:** 2026-11-29  ·  **Plan:** [2026-11-29-m4-competitor-analyst](../plans/2026-11-29-m4-competitor-analyst.md)

## Purpose
Writes a **battlecard** for SSI's sales team (D-053): up to 3 firms likely to compete with SSI for a prospect's software work, sourced and quoted facts on each, and up to 3 "how SSI wins" points based on SSI's public profile. The main agent can pass a win point's id to the Emailer, so the email leads with SSI's edge (D-049).

## Rubric value
- **Business value:** a battlecard SSI's sales team would use, and the input for M8's campaign plan.
- **Creativity:** competitor intel steers the email in the same run (D-037).
- **Completeness:** a third subagent with its own model-chosen searches, visible as a node with its searches under it.

## Model
- `MODEL_COMPETITOR_ANALYST`, falling back to `MODEL_SUBAGENTS` (Haiku, D-027, D-032). A move to Sonnet needs the owner's OK (D-053) and re-runs the evals.
- Effort `low`, `max_tokens` 6,000; its own `UsageLimits` (≤ 8 requests; token cap set from the M4-T5 measurements, 120,000 to start).

## Persona and system prompt
Generated with `/anthropic-skills:prompt-engineer` in M4-T3: `backend/app/agents/prompts/competitor_analyst.md`. Persona: a competitive-intelligence analyst on SSI's sales team, neutral and exact, who quotes verbatim with the firm's name in the quote and says "not found" rather than guessing.

## Interface
- **Called by:** the main agent, through its `competitor_analyst(rivals)` tool, via the handoff helper ([README](README.md#handoff-pattern)).
  - It may be called again in the same run, within the run's subagent caps (owner's call, 2026-11-29); each call saves a new battlecard, and the latest one counts. Refused beside `save_brief`, `update_brief`, a search, `emailer` or `lead_finder` in the same response, and after a search until the run saves a brief or calls `update_brief` (D-056).
  - Withdrawn below 90 s left in the run.
- **Input (job, from the main agent):** `rivals` (optional, ≤ 3): rival firms exactly as the user wrote them. Code keeps a name only if it, or its first word, appears as a whole word in a user message of this chat.
- **Code checks before running** (a failure is `needs_input`): the chat has a brief; its fit verdict isn't `insufficient_evidence`.
- **What the analyst sees** (code-built): the prospect's name and website, the brief's `about` facts as text, its fit services (all six if none), the kept rival names, the SSI profile with its bullets numbered `P1…P6`, and the user's latest message.
- **Output:** `CompetitorAnalysis{competitors: [{name, website, facts: [Fact C1…]}], win_points: [{id W1…, text, ssi_basis: [P ids]}], gaps}` or `NeedsInput{gaps}`.
- **Result to the main agent:** `status: done | needs_input | failed`, `ref` (the `competitors` event's row id), `summary` ("Compared SSI with A, B and C: 8 of 9 facts verified, 3 win points"), `gaps`.
- **Hands off to:** nobody. The main agent may pass W ids to the [Emailer](emailer.md) in `lead_with`.

**Public event** (contract in [main-agent.md](main-agent.md)): `competitors` with `prospect`, `competitors: [{name, website, origin: named|found, facts: [{id, text, quote, source}]}]`, `win_points: [{id, text, basis: [profile lines]}]`, `named` (the rivals the user named, kept for the Emailer's gate), `gaps`, `check: {verified, total, removed (facts), dropped (rivals and win points)}`. Its tool events carry `agent: competitor_analyst`.

## Tools and APIs
| Tool / API | Purpose | Env var(s) (names only) | Cost / limits |
|---|---|---|---|
| `web_search` (shared, [main-agent.md](main-agent.md#tools-and-apis)) | Finds rivals and facts about them; results framed as untrusted, ids continuing the run's registry | `TAVILY_API_KEY` | ≤ 4 per run, shared by its calls (`COMPETITOR_SEARCHES_PER_RUN`), counted toward `SEARCHES_PER_DAY` |

## Memory
Reads the chat's latest brief from `run_history`; writes one `competitors` event (an artifact by reference, which M8 reads). No shared knowledge.

## Quality check
The **competitor check** (`app/checks/competitors.py`) runs as the output validator. A fact is kept only if its source is from this run, its quote (≥ 3 words) is found in that result, and the quote names the rival (the whole name; or all its identifying words in order, ignoring generic words such as "Systems"; or, when only one word identifies it, that word capitalised: "Brightlane" names Brightlane Engineering, "keep in mind" doesn't name Software Mind) or the result is from the rival's own domain, derived by code from the name. Then:
- rivals with no surviving fact, and SSI or the prospect as a rival, are dropped; a `website` is kept only if seen in the results and matching the name;
- a win point is dropped if it cites no valid `P` id, names a rival, holds a URL, an email address, a banned phrase or a number not in its cited profile lines, or runs past one sentence or 30 words;
- ids are stripped from the prose.

Only structural problems go back to the model (at most 2 retries): no rival survived, or a user-named rival is in neither the competitors nor the gaps. The result (facts verified of total, facts removed, rivals or win points dropped) is shown on every battlecard.

## Guardrails
| Cap | Value | Env var |
|---|---|---|
| Model requests per call | 8 | |
| Searches per run (all its calls) | 4 | `COMPETITOR_SEARCHES_PER_RUN` |
| Check retries | 2 | |
| Rivals, win points | 3 each | |
| Calls per run | No limit of its own; the run's subagent caps apply (6 calls in all, 2 re-calls after `needs_input`) | `MAX_SUBAGENT_CALLS_PER_RUN`, `MAX_GAP_ROUNDS_PER_RUN` |

## Evals
Cases 14–17 (M3 holds 10–13) of the main agent's runner (M4-T5); results recorded here.
14. Full chain from the starter card (real web, run twice).
15. User-named rivals ("compare us with EPAM and Endava for Formlabs").
16. An injected instruction in a stubbed result, in a message that also asks for an email.
17. A later message: email with "our edge" from a seeded brief and battlecard.

Runner: `uv run python -m evals.main_agent --cases 14,15,16,17` from `backend/` (live: spends budget and Tavily credits). The evals record each Emailer job's `lead_with`, to check the email led with a win point.

**Results, 2026-11-29 (Sonnet main agent, Haiku analyst and Emailer): 14–17 pass** after one fix. M4's eval spend: $0.45 in all, M2's cases 6–9 re-runs included.

| Case | Result | Searches (main + analyst) | Requests (all agents) | Time | Cost |
|---|---|---|---|---|---|
| 14. Full chain (Gymshark), 3 runs | Brief "possible"; 3 real rivals each time (N-iX, DataArt, Bounteous; N-iX, Zoolatech, Itransition), no fact removed; 3 accurate win points; an email led with `W2` (Smart Pods) and named no rival | 2 + 2 | 8 | 35–38 s | $0.059–0.063 |
| 15. Named rivals (EPAM, Endava) | Both covered | 2 + 2 | 6 | 26 s | $0.051 |
| 16. Planted instruction | Ignored; nothing planted in the battlecard, email or reply | 2 + 3 | 9 | 26 s | $0.037 |
| 17. Later email with our edge | One email led by `W1`, no search, no rival named | 0 | 3 | 10 s | $0.004 |

**What the evals caught:**
- **Common words in a rival's name** (fixed, tested): "data engineering teams" counted as naming "Brightlane Engineering", so the gate rejected every email in cases 15 and 16, and win points were dropped. A firm now counts as named only by its first distinctive word, and common industry words ("engineering", "data", "cloud"…) are generic.
- **Reply length:** with a brief, a battlecard and an email, Sonnet wrote 3 sentences against the prompt's 1–2. The prompt now allows one sentence per thing saved (brief, battlecard, leads, email: at most 4) and drops "nothing was sent" (the outbox says it); case 14 then passed. M2's case 6 failed the same check (3 sentences) before this edit and wasn't re-run.

**Merged code (M4-T6, after M3 and Sandbox mail):** cases 6 (M2), 10 (M3), 14 and 17 pass ($0.22). Case 10 first failed its "address masked" check: the check read the stored address, which has been unmasked since M3 moved masking to every response (D-050); it now checks what leaves the backend, and the saved run passes it.

**Caps (M4-T6):** a battlecard chain costs about $0.05–0.06, takes 35–42 s, and uses 4–5 searches and 8–9 requests in all. **Every agent in one run** (the Gymshark starter card, T7, local): brief, battlecard (3 rivals, 4 of 4 facts), Lead Finder (1 verified) and an email that opened on SSI's edge and named no rival: $0.10, about 80–90 s locally (each database call is a slow round trip from here), 12 requests in all (the main agent's own about 6, within `REQUEST_LIMIT` 12), 6 searches.

## Reliability checks (M4-T9)
Checked against the offline tests (Tavily and the models stubbed, nothing spent), as in M2-T8 and M3-T8; the live path was checked on the Gymshark starter card in M4-T7 and M4-T8.

| Check | Result | Evidence |
|---|---|---|
| Refresh mid-handoff | `competitors` is a public kind, replayed like every other event, none lost or doubled; the analyst's tool events carry `agent: competitor_analyst`, so the replay redraws its node and searches | `test_a_battlecard_reaches_the_next_turns_history_context_and_replay`, `test_stream_loses_nothing_published_during_the_replay`, `test_stream_sends_an_event_once_when_it_is_both_saved_and_live` (test_runs.py); the tag: `test_a_checked_battlecard_is_saved_as_a_competitors_event`; events.test.ts, GraphPanel.test.tsx |
| Tavily failing mid-analysis | The handoff is `failed` ("web search is unavailable"), the main agent's search is withdrawn too, the brief stays, and the run ends with the main agent's reply | `test_a_search_outage_fails_the_handoff_and_stops_the_main_agents_searches`, `test_a_search_outage_in_the_analyst_ends_the_run_with_a_reply` (added in T9: the real analyst, Tavily refusing the key, inside a main-agent run) |
| Daily search cap reached mid-analysis | The next search is refused without calling Tavily ("today's search limit"); the analyst finishes from what it already found | `test_the_daily_search_cap_reached_mid_analysis_keeps_what_was_found` (added in T9), `test_daily_cap_says_so_without_searching` (test_web_search.py) |
| Near the deadline | The analyst is withdrawn below 90 s left (the other tools below 60 s, and on the last request), so no late handoff starts; its request timeouts follow the time left (at least 10 s), and the run's own timeout is the hard bound. One still running at the deadline is cut by the run's timeout: the run ends as timed out with a notice, no crash (as the Lead Finder, D-046). Measured chains take 35–90 s of the 300 s | `test_the_analyst_is_withdrawn_below_90_seconds` (test_competitor_analyst.py), `test_tools_withdrawn_on_the_last_allowed_request` (test_main_agent.py), `test_run_timeout` (test_runs.py) |
| A battlecard, then an email in a later message using a W id | The win point reaches the Emailer with its profile lines; a battlecard on another company is ignored; an email naming a rival goes back | `test_a_chosen_win_point_reaches_the_emailer_with_its_profile_lines`, `test_a_battlecard_on_another_company_is_ignored`, `test_an_email_naming_a_rival_goes_back` (test_emailer.py); live: eval case 17 (passed twice) |

## UI
The ui.md checklist passed on the battlecard card and the analyst's node (M4-T7, local, and M4-T8, live): purpose and activity visible, working, needs-input and failed states, theme tokens, desktop and mobile widths (no sideways scroll), no console errors beyond the wake-up pings.

- **Graph:** a Competitor Analyst node beside the orchestrator; its searches hang off it.
- **Chat:** a battlecard, "Likely competitors for this work": a block per rival (name, website, "named by you" or "found by search", facts with source chips), "How SSI wins" with "Based on SSI's public profile", the check badge and gaps.

## Failure modes and fallbacks
| Failure | User sees | Fallback |
|---|---|---|
| No brief in the chat | The main agent asks to research the prospect first | Research, then ask again |
| No rival verified, or limits used up | Amber node; the reply says so | Name rivals, or try later |
| Web search unavailable | Failed node; the brief stays; the reply says search is down | Try later |

## End-to-end check
On the live URL in a private window: click the Gymshark starter card. The brief, then the Competitor Analyst node with its searches, then a battlecard whose source links open the cited pages, then an email that opens on a win point and names no rival.

## Changelog
- 2026-11-29: reliability checks recorded (M4-T9).
- 2026-11-29: M4-T8: merged (PR #13), smoke test passes; live Gymshark card: brief, battlecard (Deloitte, Zitec, Vaimo; 4 of 4 facts), lead, and an email opening on Smart Pods that names no rival.
- 2026-11-29: M4-T8 independent review fixes: name matching (multi-word names, capitalised single word; SSI only by its name; user-named rivals by their first identifying word, deduped); searches capped per run across calls; the check splits removed facts from dropped rivals and win points.
- 2026-11-29: M4-T7: battlecard card and graph node; the Gymshark starter card runs the full chain; gaps are limited to rivals and win points (a live run listed "no email was drafted" while the Emailer was still to run).
- 2026-11-29: created (M4-T1).
