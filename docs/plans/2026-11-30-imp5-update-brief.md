# IMP-5: the main agent can update the saved brief (`update_brief`)

## TL;DR
- **Goal:** when a follow-up needs something the chat's brief lacks (its website for outreach, or a figure like revenue), the main agent searches for it and **adds it to the brief**, instead of telling the user "the brief doesn't have it".
- **Trigger:** "Gymshark → let's reach out" stopped with "what is Gymshark's domain?". The brief (rated possible fit) had `website: null` because every result was a news site, and nothing after `save_brief` could change it.
- **Rubric:** Completeness (the flow finishes end to end, with agents using real tools), Business value (no dead end for the salesperson), Presentation (the updated card shows what the agent added).
- **Deadline:** submissions close Mon 30 Nov 14:00 PKT. Decision: D-056.

## High-level flow
1. User: "let's reach out" in a chat whose brief has no website.
2. Main agent sees "Website: not known" in the brief's history text and searches `"<company> official website"`.
3. It calls `update_brief(website="gymshark.com")` on its own.
4. Code checks the website (a result in this run must be hosted on it, and it must match the company name), merges it into the chat's brief and emits an updated `brief` event. The leads are kept.
5. The UI shows the updated brief card, with the new items marked "New".
6. Main agent calls `lead_finder()`, which now has the domain → leads → emailer.
7. Same path for "what's their revenue?": search, `update_brief(about=[new fact])`, then a one-sentence answer.

## Where
- Branch `Bugfix-update-brief`, cut from `origin/main` (owner, 2026-11-30: ignore `M6-demo` and `Submission`). The PR goes into `main`, which Render deploys.
- Named IMP-5: IMP-3 and IMP-4 are taken on `M6-demo`.

## Context (what existed)
- `save_brief` (`backend/app/agents/main_agent.py`): once per run; runs `check_brief` (`backend/app/checks/sources.py`), emits `brief`, sets `deps.brief`/`brief_saved`, **clears `deps.leads`**.
- `check_brief` keeps `website` only if a result in **this run** is hosted on that domain. Quotes must come from this run's results.
- `lead_finder()` takes no arguments; `find_domain` (`backend/app/agents/lead_finder.py`) reads `brief.website` or a domain in the user's latest message. A missing domain still burned the run's one `lead_finder` call.
- The handoff guards refused after a search when `brief_saved` was false ("save this run's brief with save_brief first"). In a follow-up run, that steered the model into a fresh `save_brief`, which wipes the chat's leads.
- `brief_as_text` (`backend/app/agents/brief.py`) left out `website` and the ids.
- The run engine takes the chat's latest `brief` event (`backend/app/runs.py`, `_chat_context`). The frontend appends each `brief` event as a card.

## Changes

### Backend
1. **`app/checks/sources.py`**:
   - `check_items(items, sources, *, signals) -> (kept, removed)` (the old inner `verify`, keeping the signal `date`);
   - `check_website(website, sources) -> str | None` (the old website rule);
   - `names_company(domain, company)`, moved here from `lead_finder.py`, which imports it back;
   - `check_brief` calls them; **its behaviour is unchanged** (the company-name rule applies only to `update_brief`'s website, so saving a brief behaves as before; owner-approved review point);
   - **`merge_brief(brief, prior_check, update, sources) -> (merged, check, added_ids, notes)`**, a pure function (here rather than `brief.py`, since `sources.py` imports `brief.py`):
     - check the new items with `check_items`, and keep only those whose source names the brief's company (its name's first word; review fix);
     - renumber the kept items after the **highest existing number** per prefix (F/G), mark each `new: true` (earlier items lose `new`);
     - cap the totals at 6 about and 5 signals, dropping extras with a removed reason;
     - set the website only if none is set, `check_website` accepts it, `names_company` matches and its first label has at least 3 characters (review fix: `co.uk`);
     - when a website is set, drop gaps that mention a website or domain;
     - apply `resolved_gaps` (exact match), then `add_gaps` (6 gaps at most, as `check_brief`);
     - keep fit and angle unchanged;
     - `check = {verified: prior + new kept, total: prior + new submitted, removed: prior + new removed}`.
2. **`app/agents/brief.py`**:
   - **`BriefUpdate`:** `website`, `about: list[Fact]`, `signals: list[Signal]`, `add_gaps`, `resolved_gaps`, with update-specific descriptions.
   - **`brief_as_text`:** adds a `Website: <domain>` or `Website: not known` line, and the ids (`F1`, `G2`) on each line.
3. **`app/agents/main_agent.py`**:
   - **`MainDeps`:** `brief_check` (loaded with the brief in `_chat_context`; `save_brief` sets it too), `brief_updated`, `updates`.
   - **`update_brief(update: BriefUpdate)`:** refused with no brief; beside a search, `save_brief` or a handoff; when the last response holds more than one `update_brief` call; after 2 per run (`updates` reserved before any await). If nothing is added (no item, no website): emits nothing, changes no flags, returns the reasons. Otherwise sets `deps.brief`/`brief_check`, emits `brief` with `{brief, check, updated: true}`, sets `brief_updated`, **leaves `deps.leads` and `brief_saved` alone**, returns the added ids, the website, the gaps and notes.
   - **Handoff guards:** after a search, accept `brief_saved`, `brief_updated` or any `update_brief` call that ran (review fix: a search that finds nothing must not leave the run blocked); the refusal says "add this run's findings to the brief first (update_brief for this chat's company, save_brief only to research a different company)". `update_brief` joins the sibling lists of `lead_finder`, `emailer` and `competitor_analyst`.
   - **`lead_finder` wrapper:** before using up the call, once per run (review fix), when the brief's fit is strong or possible, `find_domain` finds nothing, the run has a search left (review fix) and updates remain: "Not handed off: <company>'s brief has no website. Search for its official site, add it with update_brief, then call lead_finder. If search can't find it, ask the user for it." Otherwise the Lead Finder's own precheck answers as before.
   - **`lead_finder.py` precheck:** the missing-domain gap becomes "website domain: not known, so ask the user".
4. **`prompts/main_agent.md`:** the context line (search, `update_brief`, then answer); outreach steps 9 and the "chat already has a brief" paragraph (find the site and `update_brief` it before `lead_finder`; ask only if search fails); one `update_brief` entry in the tools list; a voice line that ids (F1, G2, L1, W1) never appear in replies (review fix).

### Frontend
5. **`events.ts`:** optional `updated` on the brief event and item; optional `new` on brief items.
6. **`BriefCard`:** an "Updated" tag in the header and a "New" marker on each new item, using the theme's tokens.

### Docs and README
7. `docs/agents/main-agent.md` (BriefUpdate, tools table, `brief` event, compact history, eval cases 23 and 24, changelog); the sibling lists in `lead-finder.md`, `emailer.md`, `competitor-analyst.md`, and the Lead Finder's missing-domain path; D-056 in `docs/decisions.md`; the roadmap row; one README sentence.

## Not in scope
Changing the fit verdict or angle on update, editing or removing existing facts, and a brief-history UI.

## Verification
- **Unit tests (pytest):** `merge_brief` (numbering, caps, fit and angle kept, signal dates, the website rules, gaps, the check counts, no prior check); `update_brief` (no brief, beside a search, two calls in one response, the cap, nothing kept, leads kept, `brief_updated` without `brief_saved`); the guards accepting an updated brief; the `lead_finder` wrapper keeping its call without a website and handing off when search can't help; `brief_as_text`; the existing `check_brief` tests unchanged.
- **Frontend tests:** the reducer carries `updated`; `BriefCard` renders the tag and markers, and none on a fresh brief.
- **All quality gates** in CLAUDE.md.
- **Eval case 23** (search and Hunter stubbed): the seeded Northwind brief with no website and "Let's reach out to them." Passes if it searches, `update_brief` sets `northwind-analytics.example`, no new `save_brief` runs, and the Lead Finder looks someone up. Result: pass, $0.04 (2026-11-30).
- **Eval case 24** (review fix): the same, but search finds no official site. Passes if no new `save_brief` runs, no website is added, no lookup runs and the reply asks for the website. Result: pass, $0.005.
- **Before and after merge:** an independent code review before merging (done; its fixes applied above); then deploy, the smoke test (`scripts/smoke.py`), and the owner checks it live (a revenue follow-up and an outreach follow-up on a real public company; delete those test chats afterwards).
