# Lead Finder

**Status:** building  ·  **Last updated:** 2026-11-29  ·  **Plan:** [2026-11-29-m3-lead-finder](../plans/2026-11-29-m3-lead-finder.md)

## Purpose
Finds the decision-maker to write to at a company the brief rates as a fit: it asks Hunter.io for decision-makers, checks each candidate on the web, and moves to the next one when the web doesn't confirm the role (D-050…D-052). Addresses are stored true and masked by the backend in every response unless `SHOW_FULL_EMAILS` is on (D-050); emails to them go to Sandbox mail only (D-034).

## Rubric value
- **Completeness:** the second subagent in one run, with two real tools (Hunter's API and the shared web search) and a code check on its verdict; visible as its own node in the graph with its tool calls.
- **Business value:** the SDR's real first step, finding the right person, done and checked.
- **Presentation:** a leads card (name, title, masked email, "verified on the web" with its source).

## Model
- `MODEL_LEAD_FINDER`, falling back to `MODEL_SUBAGENTS` (Haiku, D-027, D-032).
- Effort `low`, `max_tokens` 3,000; its own `UsageLimits` (≤ 8 requests).

## Persona and system prompt
Generated with `/anthropic-skills:prompt-engineer` in M3-T3: `backend/app/agents/prompts/lead_finder.md`. Code: `backend/app/agents/lead_finder.py`. Persona: a careful SDR researcher who confirms one claim ("X is <title> at <company>"), moves to the next candidate when the web doesn't confirm it, and never guesses.

## Interface
- **Called by:** the main agent, through its `lead_finder()` tool (no parameters), via the handoff helper ([README](README.md#handoff-pattern)). One call per run; refused beside `save_brief`, `update_brief`, a search, `emailer` or `competitor_analyst` in the same response, or after a search until the run saves a brief or calls `update_brief`. When a strong or possible brief has no website and the run has a search and an update left, the tool refuses once per run without using up the call and asks the main agent to find the site and add it with `update_brief` first (D-056).
- **Code checks before running** (a failure is `needs_input`, no credit spent):
  - the domain: the brief's `website`, else a domain in the user's latest message that goes with the company's name (`flyzipline.com` for Zipline), else ask for the website;
  - the qualification gate (D-051): the brief's fit is `strong` or `possible`.
- **Input (code-built):** the company, the domain, how many contacts are wanted (`LEADS_PER_COMPANY`).
- **Output:** `Verified{contacts: [{candidate_id, evidence: {source_id, quote}}]}` or `NoneVerified{gaps}`; its tool events carry `agent: lead_finder`.
- **Result to the main agent:** `status: done | needs_input | failed`, `ref` (the `leads` event's row id), `summary` (e.g. "Verified on the web: Jane Doe, CTO (L1) (checked 2 candidates)"), `gaps`.
- **Hands off to:** nobody. The main agent passes a lead's id (`L1`) to the [Emailer](emailer.md).

## Tools and APIs
| Tool / API | Purpose | Env var(s) (names only) | Cost / limits |
|---|---|---|---|
| `leads_lookup()` | The next unchecked decision-maker(s) from Hunter's Domain Search (`decision_maker=true`, `type=personal`, `department=LEAD_DEPARTMENTS`; one call fetches all the run's candidates, `(1 + LEAD_RETRIES) × LEADS_PER_COMPANY`): id, name, position, department; never the email. Code sets the domain and paging and serves the cache first; addresses stay server-side | `HUNTER_API_KEY`, `LEADS_PER_COMPANY`, `LEAD_RETRIES`, `LEAD_LOOKUPS_PER_DAY` | Free plan: 50 credits a month (credit model checked in M3-T2); ≤ 1 + `LEAD_RETRIES` calls per run; ≤ `LEAD_LOOKUPS_PER_DAY` fresh calls a day |
| `search_web(query, recent_only)` (the shared `web_search`, renamed for Haiku) | Checks a candidate's role on the web | `TAVILY_API_KEY` | ≤ 1 search per candidate (its own counter); counts toward `SEARCHES_PER_DAY` |

## Memory
Reads the chat's latest brief from `run_history`; writes one `leads` event. `lead_cache` (Hunter's results per domain and department filter, addresses included) is a cost cache, never read as knowledge (D-050). The `leads` event stores true addresses; `for_public` (`app/tools/leads.py`) masks them in the stream, the replay and the outbox API unless `SHOW_FULL_EMAILS`.

## Quality check
The output validator (code): a contact is accepted only if its id is a candidate it was shown, the quote is found in that search result's text, the quote contains the candidate's last name as a whole word and doesn't say they left ("former", "left", "until"…), and the result names the company or its domain. Each candidate counts once. This checks plausibility (the owner's bar), not employment records. A failure goes back to the Lead Finder (`ModelRetry`) to search again or take the next candidate.

## Guardrails
| Cap | Value | Env var |
|---|---|---|
| Model requests per call | 8 | |
| Verified contacts returned | 1 | `LEADS_PER_COMPANY` |
| Extra lookups after a failed check | 2 | `LEAD_RETRIES` |
| Fresh Hunter calls a day | 3 | `LEAD_LOOKUPS_PER_DAY` |
| Hunter department filter | `it,executive` | `LEAD_DEPARTMENTS` |
| Show real addresses (public) | off | `SHOW_FULL_EMAILS` |
| Searches per call | (1 + `LEAD_RETRIES`) × `LEADS_PER_COMPANY` | |

## Evals
Cases 10–13 of the main agent's runner (`uv run python -m evals.main_agent --cases 10,11,12,13`, [main-agent.md](main-agent.md#evals)). Cases 10 and 13 call Hunter for real; their results land in the shared database's lead cache, so the starter cards then cost no credit.
10. Formlabs starter card (real web and Hunter): a qualified brief, a verified lead, one email to the lead's masked address, a short reply.
11. A seeded brief rated `weak`: no lookup; the reply says the fit looks weak and asks for an address.
12. Hunter stubbed with two made-up contacts, the first not on the web: the second is verified and emailed.
13. Gymshark starter card, as 10.

**Results, 2026-11-29 (Sonnet main agent, Haiku subagents): 4 of 4 pass** ($0.26 for these runs).

| Case | Result | Requests (all agents) | Time | Cost |
|---|---|---|---|---|
| 10. Formlabs | Head of Services Engineering verified on the web, email written to them | 9 | 34 s | $0.070 (first run, cache writes) |
| 11. Weak fit | No lookup, the reply asks for an address | 2 | 4 s | $0.023 |
| 12. Second candidate | 1st rejected (not on the web), 2nd verified and emailed | 9 | 14 s | $0.008 |
| 13. Gymshark | CEO verified, email written | 10 | 36 s | $0.095 |

Eval 10's second run per starter card was dropped (the plan's "drop first" item 1) to stay within the development budget.

**Findings that changed the design:**
- `decision_maker=true` alone returned an Investor Relations director and a Head of Brand Activations; the agents rightly declined to write to them. With `department=it,executive` (`LEAD_DEPARTMENTS`, the owner's choice) it returns a CIO, a Head of Services Engineering and a CEO.
- Hunter charges **one credit per call**, not per email (`X-Credits-Used: 1` for 2 emails), so one call fetches every candidate a run may check.
- Hunter has no decision-makers for Zipline (`flyzipline.com`): that starter card was dropped (owner).
- The gateway drops a tool named `web_search` for Haiku, so the Lead Finder's search tool is `search_web` ([hackathon.md](../hackathon.md#gateway-test-results)).

## UI
- **Graph:** a Lead Finder node beside the orchestrator, before the Emailer, with its lookups and searches listed under it.
- **Chat:** a leads card per contact: name, position, masked email, Hunter's status, "Verified on the web" with the source link, and the note "Business contact from Hunter.io's public data · emails go to Sandbox mail only."

## Failure modes and fallbacks
| Failure | User sees | Fallback |
|---|---|---|
| Fit `weak` or `insufficient_evidence` | The main agent says the fit looks weak | Give an address (the M2 path) |
| No domain | The main agent searches for the official site and adds it with `update_brief` (D-056); only if search can't find it does it ask for the website (the precheck's gap: "website domain: not known, so ask the user") | Send it |
| Hunter finds nobody, fails or is out of credits; daily cap reached | The main agent asks for an address | The M2 path |
| No candidate verified | The main agent asks for a contact | The M2 path |

## Reliability checks (M3-T8)
Checked against the offline tests (Hunter and the models stubbed, no credits spent), as in M2-T8; the live path was checked on the Formlabs starter card in M3-T7.

| Check | Result | Evidence |
|---|---|---|
| Refresh mid-handoff | `leads` is a public kind, replayed like every other event (masked), none lost or doubled; the Lead Finder's tool events carry `agent: lead_finder`, so the replay redraws its node | `test_the_stream_masks_leads_addresses_live_and_in_the_replay`, `test_stream_loses_nothing_published_during_the_replay`, `test_stream_sends_an_event_once_when_it_is_both_saved_and_live` (test_runs.py); the `agent` tag: `test_a_confirmed_candidate_is_saved_as_a_leads_event` (test_lead_finder.py), events.test.ts, GraphPanel.test.tsx |
| Hunter failing or out of credits | 400/401/429 end the lookup (no retry); 403, 5xx or a network error retry once. The handoff is `needs_input`, its gap asks for an address, the lookup chip shows failed, and the main agent replies asking for an address | `test_auth_credit_and_param_errors_make_leads_unavailable`, `test_rate_limit_or_outage_retries_once` (403, 500, 503, network; test_leads.py); `test_hunter_unavailable_asks_for_an_address` (test_lead_finder.py); `test_a_lead_finder_needing_input_ends_in_a_reply_asking_for_an_address` (test_main_agent.py, added in T10) |
| Daily lookup cap reached | Fresh calls only are counted, cache hits stay free; at the cap the handoff is `needs_input` ("used up") and asks for an address | `test_daily_cap_counts_fresh_calls_only`; `test_the_daily_cap_asks_for_an_address` |
| Near the deadline | The main agent's tools, `lead_finder` included, are withdrawn below 60 s left or on the last request, so no handoff starts then; one already running is cut by the run's timeout (the run ends as timed out, no crash) | `test_no_late_lead_finder_handoff_near_the_deadline` (added in T8), `test_tools_withdrawn_on_the_last_allowed_request` (test_main_agent.py) |
| Two runs on the same new domain at once | One Hunter call: the cache is re-checked under the `admission` lock, so the others are served from the cache | `test_parallel_lookups_on_one_new_domain_make_one_call` (test_leads.py). The lock is per process; Render runs one instance |

## End-to-end check
On the live URL in a private window: click a starter card. The brief appears, then the Lead Finder node works, then a leads card, then the Emailer node and an email to that contact, listed on the Sandbox mail page.

## Changelog
- 2026-11-30: IMP-5 (D-056): with no website, the main agent finds it and adds it with `update_brief` before calling; the tool keeps its call until then; the precheck's missing-domain gap says to ask the user; `names_company` moved to `app/checks/sources.py`.
- 2026-11-29: case 10's masking check reads the address as it leaves the backend (`for_public`), not the stored one (M4-T6).
- 2026-11-29: the leads card's note says emails go to Sandbox mail only (D-034).
- 2026-11-29: reliability checks recorded (M3-T8).
- 2026-11-29: M3 code review fixes: a lead must belong to the current brief's company (the Emailer refuses others; a new brief or search clears earlier leads); a Hunter 451 caches the domain as done; the domain fallback reads only the latest message and must match the company; quotes saying the person left are rejected; duplicate ids saved once; a verified contact survives a later failed lookup; no address in the compact history.
- 2026-11-29: evals pass (M3-T6); department filter, one Hunter call per run, `search_web` name.
- 2026-11-29: created (M3-T1).
