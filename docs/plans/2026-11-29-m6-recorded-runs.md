# M6 Recorded demo runs: plan

**Status:** draft for the owner's approval. Brief by the owner's request (2026-11-29); independently reviewed (changes at the end).

## TL;DR

**Goal:** a judge sees the whole sales team at work **without spending budget and without waiting for a live run**. Real runs of the starter cards, made on the live app, are pinned at the top of the chat list, labelled **Recorded**, and replay at once (D-040, D-020). They are also the **fallback**: whenever a live run is refused or fails on our side (budget, daily caps, busy gateway, search down), the message offers "Watch a recorded run". Replays need the backend awake like any page load; the keep-alive pinger (O-21, M9) covers judging.

**Rubric criteria served:**
- **Presentation:** the first screen is presentable whatever earlier visitors did; a full run is one click away.
- **Completeness / pass-fail filter ("works end to end", "no crashes"):** if the $25 or the daily caps run out during judging, judges still see every agent's real output instead of a dead end.

**High-level flow**
```
Record (once, T5):  live app → click each starter → real run(s) → pin script marks the chat recorded
Visitor opens app → sidebar: "Recorded runs" (pinned, badge) above everyone's chats
  ├─ opens a recording → replay of its stored events (as any chat today) + a "Recorded" banner
  │     └─ no composer; [Run it live] starts the same prompt in a new chat (normal limits)
  ├─ empty state: "Watch the recorded run" for each starter that has one (shown even when search is down)
  └─ a live run refused or failed on our side → message + [Watch a recorded run]
```

**Why it is small:** chats already persist every public event and replay them on open (`GET /chats/{id}/events`). A recording is an ordinary chat with a flag; no new event types, no change to any agent. Recordings stay in the database, not in the repo: bundling them as static files would put real Hunter-sourced names into the public git history.

## Decisions you approve with this plan

| ID | Decision |
|---|---|
| D-056 (new) | **Recorded runs are ordinary chats flagged as recorded** (nullable `recorded_label` and `recorded_rank` on `sessions`, additive, D-024). They are listed first, labelled, and **read-only**: the backend refuses new messages in them (new error kind `recorded_chat`, 409), so no visitor can change the demo. Made only by a pin script (owner or Claude, reading `DATABASE_URL` by name); no admin UI (D-046). **Fallback:** "Watch a recorded run" shows on every refusal or failed run except input and state errors (`input_too_long`, `other` on empty input, `chat_busy`, `not_found`, `recorded_chat`, `timer_*`); it opens the recording whose first prompt equals the visitor's text, else the first. M9's database clean-up keeps recorded chats; `SHOW_FULL_EMAILS` stays off. |

**Open questions for you** (my recommendation first):
1. **First view:** keep the empty state with live starter cards, each with a "Watch the recorded run" link (recommended: live runs are the stronger proof, the recording is one click away). This **edits D-040 and the roadmap's M6 row in place** ("the first view" becomes "one click from the first view"). **Or** open the app on a recording, as D-040 says today.
2. **Replay pacing:** instant, plus an optional **[▶ Replay · sped up]** button in recordings that re-plays the stored events at an even pace (~15–20 s per run), so the agent graph lights up agent by agent with the new glow (recommended: it shows orchestration, which judges score; frontend only, no event-schema change; the label says it is sped up, never live). **Or** instant only.
3. **Which recordings:** the two starters (recommended), **or** add a third.

## Design

### Backend (T2)
- `migrations/005_recorded.sql`: `ALTER TABLE sessions ADD COLUMN recorded_label text, ADD COLUMN recorded_rank integer;` (nullable, additive; today's `list_sessions` selects named columns, so live code is unaffected).
- `db.list_sessions`: recorded chats first (by rank), then the rest newest first; recordings never fall off (`CHAT_LIST_SIZE` counts only the others). `GET /chats` adds `recorded: {label, prompt} | null`, where `prompt` is the chat's first user message: the key the frontend uses to match a starter or a visitor's text, and the text [Run it live] sends.
- `POST /chats/{id}/messages` on a recorded chat → `refuse("recorded_chat", 409)` before any limit counts: "This is a recorded demo run, so it can't continue. Start it live in a new chat." (No timer guard: the pin script refuses chats with pending timers and no new run can start in a recording, so none can exist.)
- `scripts/pin_recorded.py --chat <uuid> --label "<text>" --rank <n>` and `--unpin <uuid>`: refuses a chat with a running run or a pending timer; prints what it changed. Reads `DATABASE_URL` by name.
- `scripts/smoke.py`: `GET /chats` returns at least one recording and its events replay (`run_finished` present), so a later deploy or M9's clean-up can't silently lose the demo.
- Masking (D-050) is unchanged: the replay already goes through `for_public`.

### Frontend (T3), per [ui.md](../ui.md)
- **Sidebar:** a "Recorded runs" group above the chats; each row has a "Recorded" badge and its label.
- **Recording view:** a banner ("Recorded demo run · a real run from {date}, replayed without spending budget"); the composer is replaced by **[Run it live]** (sends `recorded.prompt` in a new chat) and **[New chat]**.
- **Timer cards in a replay** show "Ran" when a later `user_message` in the chat carries that timer's id in `scheduled`, since `GET /timers` lists a ran timer for only 24 h (`TIMER_EXPIRY_H`) and the card would otherwise look unfinished after day one.
- **Empty state:** "Watch the recorded run" for each starter whose text equals a recording's `prompt`, rendered outside the `search` gate and while the backend wakes, so it is there when search is down and on a phone (where the sidebar starts closed).
- **Fallback button** on both paths: an admission refusal (the `error` prop) and a run that finished failed (the `notice` item, which keeps `error_kind`). Old public chats that failed on budget will show it too; that is fine.
- **Paced replay** (if question 2 is yes): `useChatStream` keeps the raw events of a recording so they can be re-fed to the reducer at an even pace.
- Theme tokens only; works at 375 px; keyboard reachable.

### Docs (T1)
D-056 in decisions.md (and D-040 edited in place if question 1 is the recommendation); ui.md (sidebar, recording view, fallback); main-agent.md's error table and status list (`409 recorded_chat`, its "Recorded runs (M6)" rows made real) and emailer.md's row; README Features (recorded runs, D-035); roadmap (tasks, NOW/NEXT, IMP-2 marked done: PR #18 merged); M9's clean-up line keeps recorded chats; CLAUDE.md repo layout names `pin_recorded`.

### Misc: IMP-3, done on this branch (owner's request, 2026-11-29)
The working agent's glow is more dramatic: the `glow` token (theme.ts) is a dark ring, a strong inner glow and two widening blooms; the breathe is deeper and faster (opacity 0.35↔1, scale 1↔1.05, 1.8 s); the working card sits above its neighbours; the floor gutter is 30 px in both places (`.scroller` padding and `FLOOR_PADDING`) so the halo isn't clipped. Reduced motion keeps a steady glow. ui.md updated. Checked in the browser with a simulated working card (no budget); a 375 px check goes in T3's browser pass.

## Owner actions

| Item | Blocks |
|---|---|
| Answer the three open questions with the approval | T1 |
| Copy `.env.local` into the worktree (or run the pin script yourself), so the script reads `DATABASE_URL` | T5 |
| Who clicks the starters on the live URL in T5: Claude through the built-in browser (recommended) or you | T5 |
| Open the PR (O-27) | T4 |
| O-41: Render's `RUNS_PER_DAY`; the recording runs count against it and against `RUNS_PER_VISITOR_PER_DAY` (5) | T5 |

## Tasks

| ID | Task | Touches | Acceptance |
|---|---|---|---|
| M6-T1 | Docs | docs/, CLAUDE.md, README.md | Every doc above says the same thing; one fact in one place |
| M6-T2 | Backend: flag, list order, refusal, pin script, smoke check | backend/migrations/, backend/app/, backend/scripts/, backend/tests/ | Tests: recordings first and never pushed off, `prompt` returned; a message refused with `recorded_chat` before limits count; the script pins, unpins and refuses a busy chat. All backend gates pass |
| M6-T3 | Frontend: sidebar group, recording view, timer "Ran" from the replay, starter links, fallback on both paths (+ paced replay if approved) | frontend/ | Tests for each, including a refused admission and a failed `run_finished`; gates pass; browser check at desktop and 375 px (a recording reachable from the first screen; the glow not clipped at fit zoom) |
| M6-T4 | Ship (independent code review first; the owner opens the PR) | any | Smoke test passes on the live URL |
| M6-T5 | Record the starters on the live app and pin them | live data | Each recording shows its full chain, else it is re-recorded: **Formlabs** brief → Lead Finder → Emailer → timer → follow-up in the **same** chat; **Gymshark** brief → Competitor Analyst → Lead Finder → Emailer. Replays fully on the live URL, leads masked; the smoke check sees them; **the owner reads the outputs** ("output a salesperson would actually send") |
| M6-T6 | Reliability checks | any | Refresh during a recording; a recording while the backend wakes; a live run refused locally (`MAX_CONCURRENT_RUNS=0` → `busy`) shows the fallback and it opens; posting to a recording is refused; two visitors open one recording |
| M6-T7 | Polish, close, owner's live sign-off | frontend/, docs/ | [Definition of done](../workflow.md#5-definition-of-done) |

**Budget:** T5 ≈ 3 live runs plus retakes, ≈ $0.50 at most; everything else uses tests or no LLM at all.

**Risks:**
- A later milestone (M7, M8) that changes what a starter does, or edits the `STARTERS` text, breaks the match with its recording: re-record with the pin script (a few minutes); M9 re-checks the recordings and their links.
- A recording shows the agents as they were on its date: the banner states the date.

## Review changes

Independent review (fresh reviewer, 2026-11-29). **Applied:** the T6 refusal uses `MAX_CONCURRENT_RUNS=0` (`RUNS_PER_DAY=0` turns that cap off); timer cards in replays show "Ran" from the replay, since ran timers leave `GET /timers` after 24 h; question 1 now says it edits D-040 in place; `GET /chats` returns each recording's first prompt as the matching key, and the `STARTERS` drift risk is listed; the starter links are rendered outside the search gate and checked at 375 px; the fallback also shows on failed runs (the notice keeps `error_kind`); T5 lists each starter's full chain and budgets for retakes; the fallback rule became "every refusal except input and state errors" instead of a list of 10 kinds; D-057 was folded into D-056; the dead timer-run refusal was dropped; docs targets corrected (main-agent.md's status list, README, roadmap IMP-2); owner actions added; a smoke check for recordings; the paced replay is labelled "sped up" and keeps raw events; the TL;DR names its reliance on the backend being awake. **Not applied:** none rejected. On the glow, ui.md's "no neon" still holds: the halo is the theme's green, made stronger by the owner's request, so D-021 needs no edit.
