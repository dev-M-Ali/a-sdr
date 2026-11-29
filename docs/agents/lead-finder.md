# Lead Finder

**Status:** building  ·  **Last updated:** 2026-11-29  ·  **Plan:** [2026-11-29-m3-lead-finder](../plans/2026-11-29-m3-lead-finder.md)

## Purpose
Finds the decision-maker to write to at a company the brief rates as a fit: it asks Hunter.io for decision-makers, checks each candidate on the web, and moves to the next one when the web doesn't confirm the role (D-050…D-052). Emails are masked whenever shown unless `SHOW_FULL_EMAILS` is on (D-050); nothing is sent.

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
- **Called by:** the main agent, through its `lead_finder()` tool (no parameters), via the handoff helper ([README](README.md#handoff-pattern)). One call per run; refused beside `save_brief`, a search or `emailer` in the same response, or before this run's brief is saved when the run searched.
- **Code checks before running** (a failure is `needs_input`, no credit spent):
  - the domain: the brief's `website`, else a domain the user wrote in this chat, else ask for the website;
  - the qualification gate (D-051): the brief's fit is `strong` or `possible`.
- **Input (code-built):** the company, the domain, how many contacts are wanted (`LEADS_PER_COMPANY`).
- **Output:** `Verified{contacts: [{candidate_id, evidence: {source_id, quote}}]}` or `NoneVerified{gaps}`; its tool events carry `agent: lead_finder`.
- **Result to the main agent:** `status: done | needs_input | failed`, `ref` (the `leads` event's row id), `summary` (e.g. "Verified on the web: Jane Doe, CTO (2nd of 2 candidates)"), `gaps`.
- **Hands off to:** nobody. The main agent passes a lead's id (`L1`) to the [Emailer](emailer.md).

## Tools and APIs
| Tool / API | Purpose | Env var(s) (names only) | Cost / limits |
|---|---|---|---|
| `leads_lookup()` | The next unchecked decision-maker(s) from Hunter's Domain Search (`decision_maker=true`, `type=personal`): id, name, position, department; never the email. Code sets the domain and paging, serves the cache first, masks every email | `HUNTER_API_KEY`, `LEADS_PER_COMPANY`, `LEAD_RETRIES`, `LEAD_LOOKUPS_PER_DAY` | Free plan: 50 credits a month (credit model checked in M3-T2); ≤ 1 + `LEAD_RETRIES` calls per run; ≤ `LEAD_LOOKUPS_PER_DAY` fresh calls a day |
| `web_search(query, recent_only)` (shared) | Checks a candidate's role on the web | `TAVILY_API_KEY` | ≤ 1 search per candidate (its own counter); counts toward `SEARCHES_PER_DAY` |

## Memory
Reads the chat's latest brief from `run_history`; writes one `leads` event. `lead_cache` (masked Hunter results per domain) is a cost cache, never read as knowledge (D-050).

## Quality check
The output validator (code): a contact is accepted only if its id is a candidate it was shown, the quote is found in that search result's text, the quote contains the candidate's last name as a whole word, and the result names the company or its domain. A failure goes back to the Lead Finder (`ModelRetry`) to search again or take the next candidate.

## Guardrails
| Cap | Value | Env var |
|---|---|---|
| Model requests per call | 8 | |
| Verified contacts returned | 1 | `LEADS_PER_COMPANY` |
| Extra lookups after a failed check | 2 | `LEAD_RETRIES` |
| Fresh Hunter calls a day | 3 | `LEAD_LOOKUPS_PER_DAY` |
| Show real addresses (public) | off | `SHOW_FULL_EMAILS` |
| Searches per call | (1 + `LEAD_RETRIES`) × `LEADS_PER_COMPANY` | |

## Evals
TBD in M3-T6 (cases 10–12 of the main agent's runner).

## UI
- **Graph:** a Lead Finder node beside the orchestrator, before the Emailer, with its lookups and searches listed under it.
- **Chat:** a leads card per contact: name, position, masked email, Hunter's status, "Verified on the web" with the source link, and the note "Business contact from Hunter.io's public data · email masked · nothing is sent."

## Failure modes and fallbacks
| Failure | User sees | Fallback |
|---|---|---|
| Fit `weak` or `insufficient_evidence` | The main agent says the fit looks weak | Give an address (the M2 path) |
| No domain | The main agent asks for the website | Send it |
| Hunter finds nobody, fails or is out of credits; daily cap reached | The main agent asks for an address | The M2 path |
| No candidate verified | The main agent asks for a contact | The M2 path |

## End-to-end check
On the live URL in a private window: click a starter card. The brief appears, then the Lead Finder node works, then a leads card, then the Emailer node and an email to that contact, listed on the Outbox page.

## Changelog
- 2026-11-29: created (M3-T1).
