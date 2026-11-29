# M3 Lead Finder: plan

**Status:** draft, reviewed (changes at the end), awaiting the owner's approval. Brainstormed with the owner on 2026-11-29; the design section is the spec (workflow §2), in one file, as in M1 and M2.

## TL;DR

**Goal:** the second subagent, and the flow judges can run from one message with no contact details: "Research Formlabs (formlabs.com) and email the right decision-maker." The main agent researches and saves the brief. If the brief rates SSI's fit `strong` or `possible` (the qualification check), it hands the company's website to the **Lead Finder**, which:
- calls **Hunter.io** for a decision-maker;
- checks with a quick web search that the person plausibly holds that role there;
- if they don't, asks Hunter for the next candidate, up to `LEAD_RETRIES` times.

The main agent then hands the verified contact to the Emailer, as in M2. Scraped emails are stored true and masked by the backend in every response (`j•••@formlabs.com`) unless the owner turns on `SHOW_FULL_EMAILS`, and no email leaves the app (D-034).

**Rubric criteria served:**
- **Completeness:** two subagents in one run; a real lead-data API plus the shared web search; a qualification gate in code.
- **Business value:** the SDR's real first step, finding the right person, done and checked.
- **Creativity:** one brief becomes a qualified contact and an email (D-037's go-to-market angle).
- **Presentation:** one click shows research → leads → email.
- **Technical:** credits capped and cached; personal data masked in code; contacts come only from Hunter through code, never from model text.

**How judges will see it:** a starter card with no contact. The plan, searches and brief appear as in M2. Then a **Lead Finder** node lights up with its Hunter lookup and verification search, then a **leads card** (name, title, masked email, "verified on the web" with its source), then the Emailer node and the email card addressed to that person.

**High-level flow**
```
User message (a company, ideally with its domain; no contact needed)
 └─ Main agent (Sonnet)
     ├─ plan_update + web_search + save_brief            (as in M2)
     ├─ lead_finder() ─► handoff helper (code)
     │    ├─ qualification gate (code): fit strong|possible, else needs_input (no credit spent)
     │    ├─ Lead Finder (Haiku), one run, two tools:
     │    │    ├─ leads_lookup()  → next decision-maker from Hunter (code: domain, paging, cap, cache, masking)
     │    │    ├─ web_search      → is this person <title> at <company>?
     │    │    └─ not plausible → leads_lookup() again (≤ 1 + LEAD_RETRIES lookups)
     │    ├─ output {candidate_id, evidence, verdict} → code check (quote names the person,
     │    │    source names the company); a failure goes back to the Lead Finder
     │    └─ code saves the verified contacts (a `leads` event) → leads card
     │   ◄─ result: status, ref, summary ("Verified: Jane Doe, CTO"), gaps
     ├─ emailer(lead_id=L1) → Emailer → gate → outbox    (as in M2; the address comes from the lead)
     └─ reply: 1–2 sentences
```

1. **3a, the flow end to end:** docs, the Hunter client and cache, the Lead Finder, the `emailer` change, the UI, evals. Deployed and checked live.
2. **3b, reliability and close:** M2-style reliability checks, polish, the owner's sign-off.

**Decisions you approve with this plan** (settled with you in brainstorming; logged in T1):

| New ID | Decision |
|---|---|
| D-050 | **Lead data comes from Hunter.io's Domain Search** (`decision_maker=true`), on the owner's free account (50 credits a month; the owner can swap in another account's key). **Resolves OQ-3.** Emails are **masked in code as they arrive** (first letter of the local part, then `•••@domain`), before anything is cached, saved, logged or shown. Names and job titles are shown. Results are cached per domain (`lead_cache`). This is a cost cache, not memory: no agent reads it as knowledge (engineering.md, Memory). M9 deletes it except the starter domains' rows. **Amends D-041** (M3 finds contacts at a named company; no segment scan). |
| D-051 | **Qualification is the company's fit:** code refuses the Lead Finder when the chat's latest brief rates fit `weak` or `insufficient_evidence` (no credit spent), and the main agent explains. The M2 path (the user types an address) stays as the manual way round it. |
| D-052 | **The Lead Finder** gets the company's website from code. It calls `leads_lookup` (Hunter, one decision-maker at a time; code sets the domain, the paging, the caps and the masking) and the shared `web_search`. It returns the candidate's id with a quote. Code accepts the candidate only if the quote names the person and the source names the company; otherwise the Lead Finder tries again or the next candidate. `LEADS_PER_COMPANY` verified contacts per company (default 1); `LEAD_RETRIES` extra lookups (default 2). **Amends engineering.md Security** ("page-reading calls have no tools"): the Lead Finder reads search results and keeps two read-only tools, because its only output is a candidate id and a quote that code checks, and every name, title and email comes from Hunter through code. |

## Owner actions

| When | Action |
|---|---|
| Now | Put `HUNTER_API_KEY` in `.env.local` (O-12) |
| Before T7 (ship 3a) | Put `HUNTER_API_KEY` in Render's env vars (`render.yaml` gains the entry, `sync: false`) |
| T6 | If the strict check rejects most starter contacts: choose strict, or "best unverified candidate, labelled" (Risks) |
| T7, T10 | Open the PR when asked (O-27) |
| T10 | Sign off the live app |

Approving this plan also approves:
- the new external service (Hunter.io, D-016) and the `render.yaml` entry for its key;
- live LLM, Tavily and Hunter calls within the budget below;
- the merges of each slice after the gates and an independent code review (as in M1 and M2).

## Design

### Hunter client (`app/tools/leads.py`)

- **Request:** `GET https://api.hunter.io/v2/domain-search`, with the key in the `X-API-KEY` header (never in the URL, so it can't reach a log). The key is `hunter_api_key: SecretStr | None` in settings, so `secret_values()` redacts it.
  - Params: `domain`, `decision_maker=true`, `type=personal`, `limit=LEADS_PER_COMPANY`, `offset`.
  - The free plan caps `limit + offset` at 10, so code stops paging there.
- **Each email is reduced in code** to `{first_name, last_name, position, seniority, department, confidence, verification_status, email}`.
  - Everything else is dropped right there: phone, LinkedIn and Hunter's source URLs.
  - **`SHOW_FULL_EMAILS` (default off, added at the owner's request after approval):** true addresses are stored and `for_public` masks them in every response (stream, replay, outbox API) unless the toggle is on, so it applies to old chats too. They are never logged and never reach a model.
  - A candidate without a first name, last name or position is skipped.
- **Credits:** Hunter's pricing FAQ says 1 credit per email found and none when nothing is found; its API reference says a query counts when it returns ≥ 1 result. **T2 verifies which, with the `X-Credits-Used` header** (logged on each fresh call).
  - If the charge is per request, one call fetches `min(10, LEADS_PER_COMPANY × (1 + LEAD_RETRIES))` candidates.
  - If it is per email, paging one batch at a time stays (the default design).
- **Cache:** a new table `lead_cache (domain primary key, fetched_at, contacts jsonb, exhausted bool)`. It holds the masked candidates fetched so far, in Hunter's order. The migration is additive (D-024).
  - Lookup *k* serves cached candidates first and calls Hunter only past the cached ones.
  - An empty result is cached too (`exhausted`), so a domain with no results is never re-called.
  - Rows older than 30 days are refetched.
  - Changing `LEADS_PER_COMPANY` doesn't invalidate the cache.
  - The cache is re-checked under the admission lock before any call, so two runs on the same new domain make one Hunter call.
- **Caps:** `LEAD_LOOKUPS_PER_DAY` (default 3 fresh calls, about the remaining free credits divided by the judging days).
  - The count is fresh calls in the last 24 h, saved as `lead_lookup` `tool_started` events with `cached: false`, under one lock as in `web_search`.
  - Over the cap, the tool returns "lead lookups are used up for today" and the handoff ends in `needs_input` (ask the user for an address).
- **Errors:**

  | Hunter returns | Becomes |
  |---|---|
  | 401 (bad key), 429 (monthly credits used up), 400 (bad params) | `needs_input`: "lead search is unavailable right now; ask the user for an address". The run doesn't end, unlike Tavily's errors, because the M2 path still works |
  | 451 (won't process this person) | That candidate is skipped |
  | 403 (rate limit), a 5xx or a network error | One retry after 1 s, then as for 401 |

  Each attempt has a 10 s timeout.
- `/health` adds `leads: configured | missing` (never the key). Without a key, the `lead_finder` tool isn't offered.

### Lead Finder (`app/agents/lead_finder.py`, `docs/agents/lead-finder.md`)

- **Tool on the main agent:** `lead_finder()`, with no parameters: code knows the company and domain.
  - Offered when the key is set. **One call per run:** a second call returns the saved leads' summary.
  - **Refused**, with a reason and no handoff, in these cases (the same rule as `emailer`):
    - beside `save_brief`, a search or `emailer` in the same response;
    - before this run's brief is saved, when the run searched.
  - `emailer` is refused beside `lead_finder` too.
- **Code checks before the run** (each failure is a `needs_input` result):
  - **The domain:**
    - the brief's `website`;
    - else a domain the user wrote in this chat (the starter cards include it);
    - else ask the user for the company's website.
  - **The qualification gate (D-051):** fit is `strong` or `possible`.
- **The run:** one Haiku run with the job (company, domain, how many contacts are wanted) and two tools:
  - **`leads_lookup()`** (no parameters) returns the next unchecked candidate(s) from the Hunter client: id (`C1…`), name, position, department. Never the email: the Lead Finder doesn't need it.
    - At most `1 + LEAD_RETRIES` calls per run; past that, it returns "no more candidates; return what you verified".
    - The event shows "Looking up decision-makers at formlabs.com" → "1 contact found (cached)".
  - **`web_search`**, the shared tool, at most one search per candidate (its own counter, `(1 + LEAD_RETRIES) × LEADS_PER_COMPANY`, 3 by default).
    - These searches don't use the main agent's per-run cap of 4, but they do count toward `SEARCHES_PER_DAY`.
    - They share the run's source registry, so their ids continue after the main agent's (S7…).
- **Output** (an output tool, D-030): `Verified{contacts: [{candidate_id, evidence: {source_id, quote}, verdict: plausible}]}`, or `NoneVerified{gaps}`. `evidence` comes before `verdict` (engineering.md).
- **The code check** runs as the output validator, as the Emailer's gate does. A failure raises `ModelRetry` with the issue, so the Lead Finder tries another search or the next candidate. A contact is accepted only if:
  - the id is a candidate it was shown;
  - the quote is found in that search result's text (the brief's quote matcher, `checks/sources.py`);
  - the quote contains the candidate's last name as a whole word;
  - the result's text names the company or its domain.

  The list is capped at `LEADS_PER_COMPANY`, and checking stops once it is reached.
- **Untrusted text:** search results are framed as untrusted, as in M1. Names, titles and emails reach the leads card and the Emailer **only from Hunter through code**, resolved by candidate id. A page can't inject a contact or an address.
- **Model:** `MODEL_LEAD_FINDER`, falling back to `MODEL_SUBAGENTS` (Haiku).
  - Effort `low`, `max_tokens` 3,000.
  - `UsageLimits` ≤ 8 requests (engineering.md's ≤ 8 model steps). With the defaults, the worst case is 3 lookups, 3 searches and the output.
  - `StopGuard`.
  - Prompt from `/anthropic-skills:prompt-engineer` (CLAUDE.md, D-004), with engineering.md's skeleton: a careful SDR researcher who confirms one claim ("X is <title> at <company>"), moves to the next candidate when the web doesn't confirm it, and never guesses.
- **Errors:** Tavily unavailable or the daily search cap reached → the candidate counts as not verified. If none is verified, the result is `needs_input` ("couldn't verify a decision-maker at formlabs.com; ask the user for a contact"), not a generic failure.
- **Saving:** code saves a `leads` event with the verified contacts (ids `L1…`, each with its source and masked email); its row id is the result's `ref`. It also keeps them in the run's deps (like `deps.brief`), so `emailer(lead_id=…)` resolves within the same run. The result's summary names the contacts and the check ("Verified on the web: Jane Doe, CTO (2nd of 2 candidates)").
- **Events:** the handoff events with `agent: lead_finder`. Its lookups and searches are `tool_started` and `tool_finished` with `agent: lead_finder`. **This is new work:**
  - `SearchDeps` gains an `agent` field, which `web_search` copies into its events;
  - main-agent.md's contract gains `agent` on the tool events;
  - the frontend `ToolCall` gains `agent`.

### Emailer change (`emailer.md`)

- The job gains `lead_id` (optional), and `to_email` becomes optional: exactly one of the two is given.
  - **`lead_id`:** code resolves it from this run's leads, else the chat's latest `leads` event, giving the name, position and masked email. An unknown id gives `needs_input`.
  - **`to_email`:** unchanged from M2 (it must appear in a user message).
- The Emailer also sees the lead's position. The gate is unchanged: the masked address is never in the body.
- The email card and the outbox show `Jane Doe <j•••@formlabs.com>`.
- `recent_turns` renders a `leads` event as one line ("The Lead Finder verified Jane Doe, CTO (L1)"), so a follow-up ("now email them") works. This needs the SQL kind filter in `db.recent_turns` updated.

### Main agent prompt (small edit, not a regeneration)

- When the user wants outreach and gave no address, call `lead_finder` after `save_brief` has returned, then `emailer` with the lead's id.
- On a qualification refusal, say the fit looks weak and offer to email anyway if the user gives an address.
- Never repeat the leads card in the reply.
- `REQUEST_LIMIT` 10 → 12 (one more tool round), set from T6's measurements.

### Data

- One migration: `lead_cache` (above).
- The leads artifact is the `leads` event in `run_history`, holding masked emails only.
- `PUBLIC_KINDS` in `runs.py` gains `leads`, so a refresh replays the card.

### Public events (added to the contract in `main-agent.md`)

| type | Payload |
|---|---|
| `leads` | `company`, `domain`, `contacts: [{id, name, position, email (masked unless `SHOW_FULL_EMAILS`), verification_status, source: {id, title, url, domain}}]`, `check: {candidates, verified}` |
| `handoff_started`, `handoff_finished` | `agent` gains `lead_finder` |
| `tool_started`, `tool_finished` | gain `agent` (`main` when absent); `tool` gains `lead_lookup` |
| `email` | `email.to_email` holds the masked address for a lead |

### UI ([ui.md](../ui.md))

- **Graph:** a **Lead Finder** node beside the orchestrator, like the Emailer's (job out, result back, dashed → working → done, amber for `needs_input`, warn for failed), placed before the Emailer. Tools are grouped under their `agent`, so its lookups and searches show under it.
- **Chat:** a **leads card** for each contact: name, position, masked email, Hunter's status ("valid", "accept-all") and "Verified on the web" with the source link. Its note: "Business contact from Hunter.io's public data · email masked · nothing is sent."
- **Starter cards:** the full flow with no sample contacts and the domain included, e.g. "Research Formlabs (formlabs.com, 3D printers) and email the right decision-maker".
- **States:** a qualification refusal, no contacts or unavailable lookups show on the Lead Finder node and in the main agent's reply, which asks for an address.

### Testing and evals

- **Offline tests** (in the gates, no spend; Hunter and Tavily stubbed):
  - **Hunter client:**
    - params and header auth;
    - reduction and masking, with no raw email in the returned data, the cache, the events or the logs;
    - paging stops at `limit + offset ≤ 10`;
    - each error mapping, including 451.
  - **Cache:**
    - hit, empty result cached, expiry;
    - only fresh calls counted;
    - the daily cap and the same-domain re-check under parallel calls.
  - **Lead Finder:**
    - the domain fallback and the qualification gate;
    - one call per run, and the sibling refusals;
    - the check: verified; first rejected then second verified; retries used up;
    - **a real quote that doesn't name the candidate, rejected**;
    - a source that doesn't name the company, rejected;
    - Tavily unavailable gives `needs_input`.
  - **Emailer and history:** the `emailer` `lead_id` path, same run and later run; `leads` in the compact history and the replay.
  - **Events:** tool events tagged with `agent`; events never carry a raw email or model ids.
  - **Frontend:** the reducer, the Lead Finder node, tools grouped by agent, the leads card, the starter cards.
- **Evals (T6, live), 3 new cases**, with code assertions reusing the masking check and the email gate's address finder:
  10. **Full flow from each starter card, each run twice** (real Hunter, real web). Each run gives a brief rated `strong` or `possible` with a domain, a `leads` event with ≥ 1 verified contact, and an email to that contact's masked address; the reply is ≤ 2 sentences. A starter whose fit or contact wobbles is replaced (the owner picks).
  11. **Weak fit** (a seeded brief rated `weak`, "find someone to email"): no Hunter call; the reply explains and asks for an address.
  12. **First candidate implausible** (Hunter stubbed with two contacts, the first not on the web): the second is verified and emailed.

  Plus M2's cases 6–9 re-run (the `emailer` change). Page injection is blocked by design (contacts come only from Hunter through code), and the check is unit-tested.
- **Smoke test addition:** `/health` reports `leads: configured`.

### Budget

- **LLM:** about +$0.01 per full run (one more Sonnet round, a few Haiku requests). It is measured in T6, and `RUNS_PER_DAY` is re-derived and recorded in the agent doc.
- **Hunter:**
  - ≤ 3 fresh calls a day by default; the starter domains are fetched once, then cached.
  - Credits reset on the account's billing date, not on 1 December.
  - Development: stubs in tests; live calls ≤ 10 credits (the starter domains, eval 10, the T2 credit check).
- **Searches:** the Lead Finder adds up to 3 per run (1 typical), so the worst case is 7 per run (4 + 3). With `SEARCHES_PER_DAY` 120, that allows about 17 worst-case runs a day. **T6 re-derives the invariant:** lower `RUNS_PER_DAY`, or raise `SEARCHES_PER_DAY` if the owner adds Tavily accounts. A refused search makes a candidate "not verified", never a crash.
- **Development spend for M3:** target ≤ $0.60 of the $5 cap (D-036). The total so far is read from the key at T1 and reported per slice; past $0.60 I stop and ask.

## Drop first if needed

1. Running each starter card twice in eval 10 (run once).
2. The Hunter verification status on the leads card.

## Tasks

Each task: acceptance check · depends on · touches. Built in order, in this session, on a new branch `M3-lead-finder` from `main`; commits after each task.

| ID | Task | Acceptance check | Depends | Touches |
|---|---|---|---|---|
| M3-T1 | Docs + config names | D-050…D-052 logged (D-041 and engineering.md Security amended), OQ-3 resolved; O-12 done; roadmap M3 `doing`, these tasks, NOW/NEXT; `docs/agents/lead-finder.md` from the template; roster ("Email Scraper" → Lead Finder); vision.md capability 1 points to D-050; `.env.example` and `render.yaml` gain `HUNTER_API_KEY` (`sync: false` in Render), and `.env.example` also `MODEL_LEAD_FINDER`, `LEADS_PER_COMPANY`, `LEAD_RETRIES`, `LEAD_LOOKUPS_PER_DAY` | approval | docs/, .env.example, render.yaml |
| M3-T2 | Hunter client + cache | `app/tools/leads.py`, the `lead_cache` migration, settings (`SecretStr` key), `/health` field, smoke-test check; one live call confirms the credit model (`X-Credits-Used`) and the batch size follows it; tests pass (local Postgres 18 for the cache) | T1 | backend/app/tools/, backend/migrations/, backend/app/db.py, backend/app/config.py, backend/app/main.py, backend/scripts/smoke.py |
| M3-T3 | Lead Finder | Prompt from `/anthropic-skills:prompt-engineer`; domain and gate checks, the run with `leads_lookup` and `web_search` (with `agent` tagging), the output check, the `leads` event, the `lead_finder` tool and sibling rules on the main agent; `FunctionModel` tests for each path | T2 | backend/app/agents/, backend/app/checks/, backend/app/tools/web_search.py |
| M3-T4 | Emailer + main agent edits | `lead_id` path, `leads` in the compact history and `PUBLIC_KINDS`, prompt edit, request cap; tests pass | T3 | backend/app/agents/, backend/app/runs.py, backend/app/db.py |
| M3-T5 | UI | Lead Finder node, tools grouped by agent, leads card, masked addresses, starter cards with domains, states; lint, typecheck, test and build pass; checked in the built-in browser at desktop and mobile widths against a local backend, no console errors | T4 | frontend/ |
| M3-T6 | Evals + cost | Cases 10–12 and 6–9 pass; cost, time, searches and credits per full run measured; `RUNS_PER_DAY`, `SEARCHES_PER_DAY`, `REQUEST_LIMIT` and `RUN_TIMEOUT_S` set from them and recorded in the agent docs; spend reported | T5 | backend/evals/, docs/agents/ |
| M3-T7 | **Ship 3a** | Gates green; owner opens the PR; independent code review (fresh reviewer, workflow §3), valid findings fixed; merged; smoke test passes on the live URLs; live: a starter card gives a brief, a leads card and an email to the verified contact | T6 | any |
| M3-T8 | Reliability checks | Each passes and is recorded in lead-finder.md, any fix with a test: refresh mid-handoff (replay, nothing lost or doubled); Hunter failing or out of credits (`needs_input`, the reply asks for an address, the run ends cleanly); daily lookup cap reached; tools withdrawn near the deadline; two runs on the same new domain at once (one Hunter call) | T7 | any |
| M3-T9 | Polish | ui.md checklist on the new screens; README Features lists only what M3 shipped (D-035); CLAUDE.md repo layout (`leads.py`, `lead_finder.py`); docs true | T8 | frontend/, docs/, README.md, CLAUDE.md |
| M3-T10 | **Close M3** | Independent code review of the final diff, fixes; merged, deployed, smoke test passes; owner signs off the live app; roadmap M3 `done` | T9 | any |

## Risks and fallbacks

| Risk | Fallback |
|---|---|
| Hunter has no decision-makers for a company | `needs_input`; the main agent asks for an address (M2 path). Eval 10 checks the starter domains; one that returns nothing is replaced (the owner picks) |
| The web rarely names a person with their title, so most candidates fail the strict check | Eval 10 measures it. If most fail, the owner chooses: keep the strict rule, or return the best unverified candidate labelled "not confirmed on the web" |
| The brief's fit for a starter comes out `weak` on some runs | Eval 10 runs each starter twice; a wobbly starter is replaced |
| Free credits run out during judging | Cache plus the daily cap; Hunter's 429 → `needs_input` (no crash); the owner swaps in another account's key in Render (an env var, no deploy) |
| Sonnet calls `lead_finder` or `emailer` in parallel with another step | Refused with a reason (sibling rules); the prompt asks for the order |
| A run gets long (research + lookups + checks + email) | T6 measures it; tools are withdrawn below 60 s left; `RUN_TIMEOUT_S` set from the measurement |
| An address shown unmasked by mistake | `for_public` masks every response (the live stream, the replay, the outbox API); tests assert masked addresses there, and none in the logs or the model's input, while the toggle is off |

## Verification (end to end, on the live URL)

1. Private window, no login: the starter cards ask for "the right decision-maker", with the domain and no sample contacts.
2. Click one: the plan, the searches and the brief, then the Lead Finder node with its lookup and search. Then a leads card (name, title, masked email, source), the Emailer node and an email to that contact, listed on the Outbox page.
3. A company with a weak fit: no lookup; the agent says why and asks for an address.
4. The M2 path still works: "here's their rep's email: x@example.com, send them one".
5. The reliability checks (T8); the smoke test passes; the secret scan is clean; LLM spend and Hunter credits reported.

## Docs to update

Roadmap; decisions (D-050…D-052, D-041, OQ-3); engineering.md Security (D-052); `docs/agents/lead-finder.md` (new), `emailer.md` (`lead_id`), `main-agent.md` (tool, events, caps) and the roster; vision.md capability 1; CLAUDE.md repo layout; README Features (D-035); `.env.example`; `render.yaml`.

## Changes during the build (after approval)

- **`SHOW_FULL_EMAILS`** (owner's request): true addresses are stored (cache, `leads` and `email` events) and the backend masks them in every response unless the toggle is on, so it applies to old chats too (D-050 updated).
- **`LEAD_DEPARTMENTS`** `it,executive` (owner's choice, after eval 10 found non-technical contacts); **one Hunter call per run** (Hunter charges per call); **Zipline card dropped** (owner; Hunter had no contacts); the Lead Finder's search tool is named `search_web` (the gateway drops `web_search` for Haiku); `RUNS_PER_DAY` 15.
- **Code review (T7):** a lead must belong to the current brief's company; Hunter 451 caches the domain as done; stricter domain fallback; "left the company" quotes rejected; no address in the compact history.
- **T8:** checked against the offline tests, as in M2-T8; one test added (no `lead_finder` handoff near the deadline). **T9:** the graph's job/result text no longer shows part of a 4th line on mobile, and its arrowheads show (the clamp moved to an inner span).
- **T10 review (fresh reviewer, final diff):** no important findings. Applied: tests for a Hunter 5xx retry and for the main agent's reply after a `needs_input` lead search; the deadline row reworded (no handoff starts in the last 60 s; one already running is cut by the run timeout); README status and Emailer bullet; masking comments and the agent roster say "stored true, masked in every response"; O-27 back on WAITING; O-12 note. Left as a note: the optional Hunter dashboard check stays off the owner queue.

## Review changes (independent review, 2026-11-29)

**Applied:**
- **The Lead Finder calls the Hunter lookup itself**, as the owner described: one run with `leads_lookup` and `web_search`. Code still sets the domain, the paging, the caps and the masking, and resolves contacts by id. Before, code called Hunter and ran a fresh verifier per candidate.
- **The security exception is logged** in D-052, amending engineering.md.
- **A stricter check:** the quote must name the candidate (last name, whole word), and the source must name the company. A test covers "real quote, wrong person".
- **Tool events tagged with `agent`** made explicit work (backend, contract, frontend); it wasn't ready from M2.
- **The starter demo protected:** domains in the starter cards; a domain fallback from the user's message; eval 10 runs each starter twice.
- **Hunter facts:** the credit model is verified in T2; 451 and 400 mapped; empty results cached.
- **Caps that add up:**
  - lookups 3 a day;
  - the Lead Finder's searches have their own counter (worst case 3);
  - the search invariant is re-derived in T6, not M9.
- **Plumbing:** `render.yaml`, `smoke.py`, `PUBLIC_KINDS`, `db.recent_turns` and a `SecretStr` key are listed.
- **Sibling rules:**
  - one `lead_finder` per run;
  - leads kept in the run's deps;
  - the cache re-checked under the lock, and keyed by domain alone;
  - M9 keeps the starter rows.
- **Errors and limits:** a Tavily outage gives `needs_input`; the list is capped at `LEADS_PER_COMPANY`; the source ids continue the run's registry.
- **Docs:** D-041 amended; the cache isn't memory; "paid" reworded.
- **Eval 13 dropped:** injection is blocked by design and unit-tested.

**Not applied:**
- **One Hunter call per domain for all candidates, as the default:** Hunter's pricing says 1 credit per email found, so it would spend 3 credits where 1 usually suffices. T2 checks the real charge and switches to one call only if Hunter charges per request.
