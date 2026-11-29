# M6-T8: the recorded run plays back in about a minute

## TL;DR
- **Goal:** opening the recorded run shows the team **working**, step by step, instead of the finished chat appearing at once. The page holds back the saved events and releases them on a clock; the agent's replies are typed out; the graph lights up each specialist as it joins. About **1 minute** for the whole multi-turn run, **no controls** (owner, 2026-11-30).
- **Trigger:** the owner, on the live app: "The recording doesn't play out, it just ends immediately … more like opening a chat than seeing a recording."
- **Rubric:** Presentation & live product (a judge alone *watches* the agents hand work to each other), Completeness incl. orchestration (the handoffs are visible as they happen, not only as a finished graph).
- **Reverses** D-057's "No sped-up replay" (owner's choice, 2026-11-30); D-057 and D-040 are edited in place.
- **Frontend only.** No backend, database, event or agent-contract change; live chats behave as today, except that the log stops pulling a reader who scrolled up back to the bottom.

## High-level flow
1. A visitor opens the recorded chat (button, sidebar, fallback link, direct link or refresh).
2. The chat's event stream opens only once the chat list has answered, so the page already knows the chat is recorded.
3. The backend sends its 56 saved events in one burst, as for any chat (D-042).
4. In a recorded chat, `useChatStream` turns each event into timed steps on a clock instead of applying it.
5. Each step is applied when its time comes; an assistant `message` is first typed out as synthetic `text_delta`s (the live-run path: the `streaming` bubble), then the real `message` replaces it.
6. The log follows the newest step unless the reader has scrolled up; the working line ("The Lead Finder is …") shows between steps as in a live run; the graph sums every turn (D-057) and animates each handoff.
7. After the last `run_finished` the view is the same as today's instant replay.
8. Leaving the chat stops the clock; reopening or refreshing always starts again from the top (owner, 2026-11-30: the easiest option).

## Context (what exists)
- `GET /chats/{id}/events` streams every saved public event after `after`, then follows live (`backend/app/api.py`). Saved events carry `id` and `run_id`, **no timestamps**; `text_delta`s are only published, never saved (`backend/app/runs.py`), so a replayed reply arrives whole.
- `useChatStream` (`frontend/src/chat/useChatStream.ts`) dispatches each SSE message to `chatReducer` at once; its `sumTurns` option is set by `App.tsx` when the open chat is recorded (`openRecorded !== null`), which is known only once the chat list has loaded. The list and the stream both start when the backend is ready, so on a refresh the stream can win and the chat shows whole, then resets when `sumTurns` flips.
- `chatReducer` applies a `text_delta` only while `running` and for the current `runId` (`user_message` sets both), and a `message` clears `streaming` (`frontend/src/chat/events.ts`). The streaming bubble and the final reply render the same plain `<p>`.
- `ChatPanel` scrolls the log to the bottom on every change of items, `streaming` or `running`, and shows the streaming text or the working line while `running`. Its `WORKING` map has no `competitor_analyst` line.
- The live backend's CORS allows only the Vercel origin (`render.yaml`), so a local frontend checks against a local backend.
- The recording's shape (live, 2026-11-30): 5 `user_message`, 5 `run_started`, 2 `plan`, 8 `tool_started` + 8 `tool_finished`, 5 `handoff_started` + 5 `handoff_finished`, 6 cards (1 `brief`, 1 `leads`, 2 `competitors`, 2 `email`), 1 `timer`, 1 `writing`, 5 `message` (282 + 948 + 502 + 220 + 128 = 2,080 chars), 5 `run_finished`.

## Changes

### Frontend
1. **New `frontend/src/chat/playback.ts`** (pure, unit-tested):
   - `PAUSE_MS`: the wait **after** each event type: `user_message` 1200, `run_started` 300, `plan` 1200, `tool_started` 700, `tool_finished` 500, `handoff_started` 1200, `handoff_finished` 800, cards (`brief`, `leads`, `competitors`, `email`, `timer`) 1500, `writing` 300, `message` 0, `run_finished` 1700 (the reply's pause sits here, so a reply and its run's end land in one tick and no stray "Working…" line shows between them); any other type 300.
   - Typing: `TYPE_CHARS = 6` characters (over `Array.from(text)`, so an emoji is never split) every `TYPE_TICK_MS = 50` (120 chars/s).
   - `playbackSteps(event): { event: PublicEvent; waitMs: number }[]`: a `message` with a `run_id` becomes its typing `text_delta`s, then the message itself; a message without one, and every other event, is one step.
   - With the recording's shape this totals about **67 s** (≈ 49 s of pauses + ≈ 17 s of typing).
2. **`useChatStream`**: the `sumTurns` option becomes **`recorded`** (one flag: sums the turns and paces the replay). When on, `onmessage` appends `playbackSteps(event)` to a queue local to the effect, each with a due time on the clock (the previous step's due time, or now if later, plus its wait). The drain has **its own timer variable** (the reconnect `timer` is separate) and on each tick, unless the effect is `closed`, applies **every step that is due**, then schedules itself for the next due time; so a background tab whose timers are throttled catches up on return instead of crawling. A malformed reply (no text) lands as one step rather than throwing, so it can't stall the queue (a `try` around `dispatch` would catch nothing: the reducer runs at render). The cleanup sets `closed`, clears both timers and drops the queue. `lastId` still tracks *received* events, so a reconnect mid-playback asks only for events not yet queued. Not recorded: unchanged (dispatch at once).
3. **`App.tsx`**: passes `recorded: openRecorded !== null`, and opens the stream only once the chat list has answered: `enabled: ready && (chats !== null || chatsFailed)` (one round trip later than today, for every chat). `listChats` gets an 8 s timeout (`client.ts`), so a hung list can't hold every chat's stream back: it counts as failed and the stream opens.
4. **`ChatPanel.tsx`**:
   - the log follows the newest content unless the reader scrolls up: any upward scroll stops the follow, and scrolling back down to within a third of the log's height from the end restarts it (80 px proved too tight in the browser check, since content keeps landing while a reader scrolls back down). The scroll runs in a layout effect that records the position it set, so a log that shrinks (a working line going away) never reads as a scroll up. Sending a message or opening a chat jumps to the bottom as today;
   - `WORKING` gains `competitor_analyst: 'The Competitor Analyst is mapping the rivals…'`.
5. **`Sidebar.tsx`**: the recorded entry's "replays instantly" becomes "plays back in a minute".

Not changed, on purpose: the banner and the button's hint ("replayed without spending budget" still holds); no reduced-motion special case (ui.md scopes that rule to the graph's animations, and a playback is content arriving over time, as in a live run). Known and accepted: once the timers list has forgotten the recorded timer (24 h), its card shows no status until the scheduled run's message plays, then "Ran in this chat".

### Docs
- `docs/decisions.md`: D-057's date becomes "2026-11-30, edited 2026-11-30"; "No sped-up replay." → "**Plays back in about a minute** (owner, 2026-11-30): the page paces the saved events and types out the replies; no backend change ([plan](plans/2026-11-30-m6-paced-playback.md))." D-040: "a real run replayed instantly" → "a real run played back in about a minute".
- `docs/ui.md`: the sidebar line ("plays back in a minute") and the recording view (the playback: pacing, typed replies, graph builds up; reopening starts over); the log's follow-unless-scrolled-up rule.
- `docs/plans/2026-11-29-m6-recorded-runs.md`: the TL;DR's "replays at once" and the "No stretch" line note the reversal and link here.
- `README.md` and the roadmap's M6 row: "replays instantly" → "plays back in about a minute".
- `docs/roadmap.md`: task row M6-T8 (this plan); NOW/NEXT: T8, then T6 (whose checks now include the playback), then T7.

## Tests
- `playback.test.ts`: a `message` splits into `ceil(chars/6)` deltas that rejoin to its text, then the message; an emoji is never split; a message without a `run_id` is one step; a non-message event is one step with its pause; an unknown type gets 300 ms; a fixture with the recording's shape (counts and message lengths above) totals **50–75 s**.
- `useChatStream.test.tsx` (new; fake `EventSource`, `vi.useFakeTimers`, `renderHook`, bounded `advanceTimersByTimeAsync`):
  - recorded: three events arriving together apply one at a time as time advances; a message shows partial `streaming` text before its item lands;
  - a jump in the clock (a throttled tab) applies every overdue step at once;
  - switching the chat id mid-playback: none of the recording's items reach the new chat;
  - unmounting mid-playback leaves `vi.getTimerCount() === 0`;
  - not recorded: every event applies at once (today's behaviour).
- `App.test.tsx`: the existing recorded-run test uses fake timers from the start and advances a bounded amount until the playback ends before asserting the summed graph and read-only bar; it also asserts that right after opening, only the first turn is visible; the stream opens only after the chat list answers.

## Acceptance
- All quality gates pass (frontend: lint, typecheck, test, build; backend untouched, `secret_scan.py` run anyway).
- Local browser check, frontend against a **local backend** reading `.env.local` (the same database, D-024, so the same recording; no model calls): the recording plays in roughly a minute, the log follows it, scrolling up stops the follow, the graph builds up, it ends identical to today's view; a refresh mid-playback starts over without flashing the finished chat; switching chats mid-playback stops it cleanly; a live chat still loads and follows normally.
- After deploy: `smoke.py --expect-recorded` passes (unchanged backend); the owner watches it on the live URL.

## Ship
- Branch `M6-demo` (carries the pushed T5 docs commit `44d231b`), independent code review, push; the owner opens and merges the PR into `main` (Vercel deploys the frontend).
- Budget: none (no LLM calls).

## Review
**First review** (fresh reviewer, 2026-11-30). **Applied:** the drain has its own timer, checks `closed` and has a chat-switch test (a stray timer would push the recording into the next chat); the stream waits for the chat list, so a refresh doesn't flash the finished chat then restart; the log follows only near the bottom; the drain runs on due times, so a background tab catches up; the browser check uses a local backend (the live CORS allows only Vercel); the reply's pause moved onto `run_finished` (no stray working line); a Competitor Analyst working line; emoji-safe chunks; no typing for a message without a run id; a malformed reply lands as one step (rather than a `try`, which would catch nothing); `vi.getTimerCount()` for the unmount test; one `recorded` option instead of two; D-057's edit date; the old plan's TL;DR. **Dropped:** the claim that the reply's formatting jumps at the end (both render plain text). **Code review** (fresh reviewer, 2026-11-30; no high findings). **Applied:** any upward scroll stops the follow (a wheel notch within the generous zone was pulled back down), measured in a layout effect; a test that a chat link waits for the chat list; `message` pause 0, so no 100 ms working line; an 8 s timeout on the chat list; a reconnect-mid-playback test; the plan's `try` contradiction; README line width. **Not applied:** following after a timer's Run from its card (the card is usually at the end; rare); memoising components against typing re-renders (live streaming already does the same, and the browser check showed no jank).

**Owner's answer** (asked whether a second open in the same tab plays instantly): the easiest option, so it always plays from the top. **Approved** by the owner, 2026-11-30.
