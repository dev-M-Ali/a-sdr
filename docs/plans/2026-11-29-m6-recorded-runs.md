# M6 Recorded demo run: plan

**Status:** draft for the owner's approval. Brief by the owner's request (2026-11-29); the owner's answers (2026-11-30) folded in; independently reviewed twice (changes at the end).

## TL;DR

**Goal:** a judge sees the whole sales team at work, over several turns, **without spending budget and without waiting for a live run**. One real, multi-turn chat is the **recorded run**: one differently styled **"Watch a recorded run"** button right below the starter cards opens it, it is pinned at the top of the chat list, labelled **Recorded**, and replays at once (D-040, D-020); its agent graph adds up every turn, so the whole team shows as having worked. It is also the **fallback**: whenever a live run is refused or fails on our side (budget, daily caps, busy gateway, search down), the message offers the same button. Replays need the backend awake like any page load; the keep-alive pinger (O-21, M9) covers judging.

**Rubric criteria served:**
- **Presentation:** the first screen is presentable whatever earlier visitors did; the full team at work is one click away. A shorter intro leaves room for it.
- **Completeness / pass-fail filter ("works end to end", "no crashes"):** if the $25 or the daily caps run out during judging, judges still see every agent's real output instead of a dead end.
- **Business value:** the recording shows a rep's real back-and-forth (asking, digging into a rival, following up), not one canned prompt.

**High-level flow**
```
Record (once, T5):  a scripted multi-turn chat (below) → pin script marks it recorded
Visitor opens app → empty state: starter cards, then [▶ Watch a recorded run · Recorded] (distinct style)
                  → sidebar: the recording pinned above everyone's chats, with a "Recorded" badge
  ├─ opens it → replay of its stored events (as any chat today) + a "Recorded" banner;
  │             the graph sums every turn's handoffs and tool calls
  │     └─ no composer; [New chat] to try it live (normal limits)
  └─ a live run refused or failed on our side → message + [Watch a recorded run]
```

**Why it is small:** chats already persist every public event and replay them on open (`GET /chats/{id}/events`). The recording is an ordinary chat with a flag; no new event types, no change to any agent. It stays in the database, not in the repo: bundling it as a static file would put real Hunter-sourced names into the public git history.

## The recording's script (T5)

One chat, every agent and a timer, with a rep's back-and-forth; each turn uses a path the agents already support:

1. *"Research Gymshark (gymshark.com), the fitness apparel brand, show who SSI competes with for their work, and email the right decision-maker leading with our edge"* → brief → Competitor Analyst → Lead Finder → Emailer. Deliberately the Gymshark starter card's text, so when a live run fails, the recording shows what that card would have done.
2. *"What would make the fit stronger, and which rival worries you most?"* → the main agent answers from the brief and battlecard in its history (Gymshark's fit measures "possible", so the question doesn't assume "strong").
3. *"How do we stack up against {the rival it named} specifically?"* → the Competitor Analyst runs again with that rival named.
4. *"Schedule a follow-up to them in 3 days, leading with that edge"* → a timer; then **Run now** on it → a thread-aware follow-up email in the **same** chat. The card states it ran early.

About 5 runs, ≈ $0.25–0.30; with retakes ≤ $0.60. Turns 2–4 get one dry run on a throwaway chat first. **Retakes:** the script alone is 5 runs, the default `RUNS_PER_VISITOR_PER_DAY`, so T5 records from a local backend started with the visitor and IP caps off (env vars at launch, no code change) and the production model names; it shares the live database (D-024), so the chat appears on the live app. A turn that misses its chain is retaken in a fresh chat.

## Decisions you approve with this plan

| ID | Decision |
|---|---|
| D-056 (new) | **The recorded run is an ordinary chat flagged as recorded** (a nullable `recorded_label` on `sessions`, additive, D-024). Recorded chats are listed first under their label, and **read-only**: the backend refuses new messages in them (new error kind `recorded_chat`, 409), so no visitor can change the demo. Made only by a pin script (owner or Claude, reading `DATABASE_URL` by name); no admin UI (D-046). In a recorded chat the graph sums every turn. **Fallback:** "Watch a recorded run" shows on every refusal or failed run except input and state errors (`input_too_long`, `other` on empty input, `chat_busy`, `not_found`, `recorded_chat`, `timer_*`). M9's database clean-up keeps recorded chats; `SHOW_FULL_EMAILS` stays off. |
| D-040 (edit in place) | "The first view" becomes **"one click from the first view"**: the empty state keeps the live starter cards, with the recorded-run button right below them (owner, 2026-11-30). The roadmap's M6 row says the same. |

**Stretch, only after T5 ships (working core first):** a **[▶ Replay · sped up]** button that re-plays the recording's stored events at an even pace (~10 s per turn), so the graph lights up agent by agent with the new glow. Frontend only; labelled as sped up, never live. Built only if you say so and time allows after the core.

## Design

### Backend (T2)
- `migrations/005_recorded.sql`: `ALTER TABLE sessions ADD COLUMN recorded_label text;` (nullable, additive; today's `list_sessions` selects named columns, so live code is unaffected).
- `db.list_sessions`: recorded chats first, then the rest newest first; recorded chats never fall off (`CHAT_LIST_SIZE` counts only the others). `GET /chats` adds `recorded` (label or null); the sidebar shows the label.
- `POST /chats/{id}/messages` on a recorded chat → `refuse("recorded_chat", 409)` before any limit counts: "This is a recorded demo run, so it can't continue. Start a new chat to try it live." `recorded_chat` added to `ErrorKind` and `MESSAGES` (run_errors.py). No timer guard: the pin script refuses chats with pending timers and no new run can start in a recording, so none can exist.
- `scripts/pin_recorded.py --chat <uuid> --label "<text>"` and `--unpin <uuid>`: refuses a chat with a running run or a pending timer; prints what it changed. Reads `DATABASE_URL` by name.
- `scripts/smoke.py`: skips the recording check when none exists; with `--expect-recorded` (after T5) it requires a recorded chat and reads its events until `run_finished`, with a timeout (the stream never closes on its own).
- Masking (D-050) is unchanged: the replay already goes through `for_public`.

### Frontend (T3), per [ui.md](../ui.md); core first, in this order
1. **Recorded-run button** below the starter cards: "▶ Watch a recorded run" with a "Recorded" tag and a one-line hint ("a full multi-turn run, replayed without spending budget"), styled apart from the starters (outlined or tinted, play icon), theme tokens only. Rendered outside the `search` gate; shown disabled ("Waking…") until the chat list loads, then enabled, or hidden if no recording exists. Opens the first recorded chat.
2. **Sidebar:** the recording on top under its label, with a "Recorded" badge.
3. **Recording view:** a banner ("Recorded demo run · a real run from {date}, replayed without spending budget"); the composer is replaced by **[New chat]**; the graph sums every turn (the reducer keeps handoffs and tool counts across `user_message` events in a recorded chat, where today it resets them each turn).
4. **Timer cards in a replay** show "Ran" when a later `user_message` carries that timer's id. Code change: the user item keeps `scheduled.timer_id` (today it keeps only a boolean); `GET /timers` lists a ran timer for only 24 h.
5. **Fallback button** on both paths. Code changes: App's `error` keeps its kind (today a plain string), and the `notice` item for a failed `run_finished` keeps `error_kind` (today text only). Old public chats that failed on budget show it too; that is fine.
6. Works at 375 px; keyboard reachable. Then the stretch, if approved.

### Docs (T1)
D-056 and the D-040 edit in decisions.md; ui.md (empty state, sidebar, recording view, fallback); main-agent.md's error table and status list (`409 recorded_chat`, its "Recorded runs (M6)" rows made real) and emailer.md's row; README Features (the recorded run, D-035); roadmap (tasks, NOW/NEXT, the M6 row, IMP-2 marked done: PR #18 merged); M9's clean-up line keeps recorded chats; CLAUDE.md repo layout names `pin_recorded`.

### Misc, done on this branch (owner's requests)
- **IMP-3 (2026-11-29):** the working agent's glow is more dramatic: the `glow` token (theme.ts) is a dark ring, a strong inner glow and two widening blooms; the breathe is deeper and faster (opacity 0.35↔1, scale 1↔1.05, 1.8 s); the working card sits above its neighbours; the floor gutter is 30 px in both places (`.scroller` padding and `FLOOR_PADDING`) so the halo isn't clipped. Reduced motion keeps a steady glow. ui.md updated. Checked in the browser with a simulated working card (no budget).
- **IMP-4 (2026-11-30):** the new-chat intro is a one-line title ("Your AI sales team") and a summary of at most 3 lines (2 on wide screens), checked at 1434, 1024 and 375 px. Full feature details may move to a modal later (owner's call).

## Owner actions

| Item | Blocks |
|---|---|
| Approve the plan; say whether the stretch is wanted | T1 |
| Copy `.env.local` into the worktree (or run the pin script yourself), so the local recording backend and the pin script read their values by name | T5 |
| Open the PR (O-27) | T4 |
| O-41: Render's `RUNS_PER_DAY`; the recording's ~5 runs count against the daily total | T5 |

## Tasks

| ID | Task | Touches | Acceptance |
|---|---|---|---|
| M6-T1 | Docs | docs/, CLAUDE.md, README.md | Every doc above says the same thing; one fact in one place |
| M6-T2 | Backend: flag, list order, refusal, pin script, smoke check | backend/migrations/, backend/app/, backend/scripts/, backend/tests/ | Tests: recorded chats first and never pushed off; a message refused with `recorded_chat` before limits count; the script pins, unpins and refuses a busy chat. All backend gates pass |
| M6-T3 | Frontend core (items 1–6 above) | frontend/ | Tests for each, including the graph sum, the timer "Ran", a refused admission and a failed `run_finished`; gates pass; browser check at desktop and 375 px |
| M6-T4 | Ship (independent code review first; the owner opens the PR) | any | Smoke test passes on the live URL (the recording check skips) |
| M6-T5 | Dry run, then record the scripted chat and pin it | live data | Every turn shows its chain (above), the follow-up in the same chat; replays fully on the live URL with the whole team on the graph, leads masked; `smoke.py --expect-recorded` passes; **the owner reads the outputs** ("output a salesperson would actually send") |
| M6-T6 | Reliability checks | any | Refresh during the replay; the replay while the backend wakes; a live run refused locally (`MAX_CONCURRENT_RUNS=0` → `busy`) shows the fallback and it opens; posting to the recording is refused; two visitors open it at once |
| M6-T7 | Polish, close, owner's live sign-off (then the stretch if approved) | frontend/, docs/ | [Definition of done](../workflow.md#5-definition-of-done) |

**Budget:** T5 ≈ $0.25–0.30, dry run and retakes included ≤ $0.60; everything else uses tests or no LLM at all.

**Risks:**
- A later milestone (M7, M8) that changes what the agents do makes the recording look dated: re-record with the pin script; M9 re-checks it.
- A recording shows the agents as they were on its date: the banner states the date.

## Review changes

**First review** (fresh reviewer, 2026-11-29). **Applied:** the T6 refusal uses `MAX_CONCURRENT_RUNS=0` (`RUNS_PER_DAY=0` turns that cap off); timer cards in replays show "Ran" from the replay, since ran timers leave `GET /timers` after 24 h; the first-view change edits D-040 in place; the button is rendered outside the search gate and checked at 375 px; the fallback also shows on failed runs; T5 lists the chain and budgets for retakes; the fallback rule became "every refusal except input and state errors"; a second decision row was folded into D-056; the dead timer-run refusal was dropped; docs targets corrected; owner actions added; a smoke check for the recording; the paced replay is labelled "sped up"; the TL;DR names its reliance on the backend being awake. On the glow, ui.md's "no neon" still holds: the halo is the theme's green, made stronger by the owner's request. (A starter-matching key it asked for became moot when the owner chose a single recording.)

**Second review** (fresh reviewer, after the owner's answers, 2026-11-30). **Applied:** turn 3 was an email "revision", which the Emailer can't do (a second email to the same lead becomes a follow-up, so Sandbox mail would show three emails); it now runs the Competitor Analyst again on the named rival, a supported path; the graph sums every turn in a recorded chat, because the reducer resets it on each `user_message` and an instant replay would show only the last run; T5 records from a local backend with the visitor and IP caps off, after a dry run, since the script alone uses the default 5 runs per visitor; the smoke check skips until T5 and reads until `run_finished` with a timeout; T3 now names the three code changes the plan had described as existing (the notice's `error_kind`, the user item's `timer_id`, App's error kind); turn 2 no longer assumes a "strong" fit; the button shows disabled until the chat list loads; turn 1 is the Gymshark starter on purpose; the follow-up is set "in 3 days" and run early with Run now, for realism; the sidebar shows the label; the T3 order and the stretch follow "working core first"; budget lowered to the measured cost. **Not applied:** none rejected.
