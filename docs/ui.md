# UI and presentation

## Why the UI is a first-class feature

- Evaluators open the URL **alone**: the UI does the presenting, and first impressions shape how every criterion comes across.
- It feeds three criteria directly: **Presentation & live product** ("live, public and easy to demo"), **Completeness** (orchestration is scored from what is visible: "they can only score what they can see"), and **Business value** (outputs that look real read as useful).

## Principles

1. **Show the agents at work.** A live view of which agent is working, what it's doing, tool/API calls, handoffs between agents, and check results. This is the signature visual of A-SDR, not a debug panel.
2. **Self-demoing.** The first screen says in one sentence what A-SDR is, and the next click is obvious. Provide sample or seeded inputs (a demo company, a sample target market) so a judge can try a full flow without typing anything clever. Judges share one state (D-009), so the seeded demo data must stay presentable whatever earlier visitors did.
3. **Never look frozen.** Agent calls take seconds each. Stream output, show per-agent status and progress, and keep the screen moving.
4. **Outputs look like the real thing.** Emails render like emails, social posts like post previews (with the image), competitor analysis and campaign plans like a clean report.
5. **Every state is designed:** empty, loading, partial, error and success. No raw errors, stack traces or blank panels.
6. **Hide what isn't ready.** Unfinished features don't appear; no dead buttons or "coming soon" clutter.
7. **Fast first impression.** Meaningful content within seconds of opening the URL.
8. **Desktop-first, tablet and mobile safe.** Judges will most likely use a laptop, but nothing may break on smaller screens.
9. **One consistent visual system.** The same tokens, components and tone everywhere.

## Backend wake-up

The backend sleeps on Render's free tier when idle ([D-017](decisions.md#decisions)), so the frontend handles a cold backend:
- On page open, ping `/health` in the background, before the visitor clicks anything.
- Treat any failure as "waking up": while the service starts, Render's own proxy answers, often without CORS headers, so the browser sees a network error rather than a clean status.
- Retry with a short per-try timeout (~5 s) every few seconds; after ~90 s, show a friendly "try again".
- While waking, show a loader that says what is happening and roughly how long it takes; disable the run actions until `/health` answers.

## Proposals (the owner decides)

**Live agent reasoning** (proposed 2026-11-28; serves Presentation and Completeness). Next to each agent's step, show a short summary of its thinking as it works.
- **Costs no extra LLM call.** With `thinking: {type: "adaptive", display: "summarized"}`, the summary comes back in the same response as the answer, and when we stream it arrives first ([gateway test](hackathon.md#gateway-test-results)).
- **Easy steps have no reasoning to show:** the model skips thinking when the next step is obvious. Show those steps' status instead.
- **It will mostly show Sonnet's steps.** Haiku 5.5 thinks too (its default effort is `medium`), but on our simple Haiku steps it usually doesn't. Its summaries are untested through the gateway.
- **Budget trade-off:** lower effort means shorter summaries or none.
- **Agent notes, not facts:** a summary can repeat text from a web page the agent read. Render it as plain text, labelled as the agent's reasoning.

## Layout

**Chat beside an orchestration graph** (adopted, D-025; serves Presentation and Completeness). The owner shaped it on the design canvas.
- **Toggleable left sidebar for chats** (D-031, replacing the earlier drawer): a "New chat" button and the list of past chats, newest first (every visitor's chats, D-020), below the recorded run (M6, D-057), always on top under its label with a "Recorded" badge and "plays back in a minute". A button at the top left opens and closes it; open by default on wide screens, closed on narrow ones. Built in M1 slice 1a, with the chat input; until then it stays hidden (principle 6).
- To its right, chat and graph panel split 50/50; they stack on narrow screens.
- **The chat log follows new content** unless the reader has scrolled up (more than a third of its height from the end), so reading an earlier card isn't interrupted; sending a message or opening a chat jumps back to the end.
- **Empty state (a new chat):** a one-line title ("Your AI sales team"), a summary of at most 3 lines (2 on wide screens), the starter cards, and right below them the **recorded-run button** (M6, D-040, D-057): "▶ Watch a recorded run" with a "Recorded" tag and the hint "A full multi-turn run, replayed without spending budget", tinted and outlined apart from the starters. It shows outside the starters' gate, disabled ("Waking the agents…") until the chat list loads, and is hidden when no recording exists or the list fails to load.
- **Recording view (M6):** a banner ("Recorded · A real run from {date}, replayed without spending budget") above the replayed chat; the composer is replaced by a read-only line and **New chat**. The chat **plays back in about a minute** ([plan](plans/2026-11-30-m6-paced-playback.md)): its saved steps arrive one by one with short pauses, each reply is typed out as in a live run, and the graph lights up each specialist as it joins; reopening or refreshing starts again from the top. The graph sums every turn's handoffs and tool calls, so the whole team shows. A timer card whose run is in the chat says "Ran in this chat" once the timers list has forgotten it (24 h).
- **Fallback (M6):** a refusal or a failed run offers "Watch a recorded run instead" under its message, except input and state errors (`input_too_long`, `chat_busy`, `not_found`, `recorded_chat`, `timer_*`) and an unreachable backend (no kind). Never inside the recording itself.
- **Sandbox mail (M2, D-034):** the sandbox email client, a page (`#/outbox`) opened from a "Sandbox mail" entry under "New chat", listing every visitor's emails (D-009), one row each that expands in place to the full email with an "Open the chat" link, under a visible notice that the agents' emails are sent there instead of to real inboxes. Every email card says "Sent to Sandbox mail · no real inbox reached". No edit or delete (as D-020).
- **Timers bell (M5, D-054):** in the header, left of "Connected", shown once the backend is ready. Its badge counts due, unhidden timers from this browser's chats (started or opened here) plus the open chat; toasts follow the same rule. Its panel lists every visitor's timers (D-054: public): "Due now" (Run, Hide; this browser's chats first, then "Other visitors"), "Scheduled" (local time and countdown, Run now) and "Recently ran" (Open the chat), with an empty state that gives an example ask. A popover on wide screens, a full-width sheet on narrow ones.
- **Toast (M5):** bottom-right, one at a time, when a timer comes due while the page is open: "Timer due: <label> · Run · ×". It hides after 15 s; hover or focus pauses it. No browser (OS) notifications.
- **Timer card and scheduled message (M5):** a `timer` event renders as a card in its chat ("Scheduled · label · local time", Run now; "Ran … · Open the chat" once run). A timer run's message renders as a muted user-side bubble labelled "Scheduled task", never as the visitor's words.
- The graph draws the star of D-018 as **a fixed star of five slots** (D-025): the orchestrator in the centre; Lead Finder top, Competitor Analyst upper left, Emailer upper right, Timers lower left (a light tool node), lower right kept for the Social Media Creator and empty until it is built (principle 6). Every built agent is on screen from the start. Each is joined only to the orchestrator by a pair of arrows from the hub's ring to its card (job out, result back, each labelled). Specialists are never joined to each other. One node per agent: a second job updates it ("done · 2 jobs").
- **Tool calls are chips under the agent that made them** (`web_search ×2`), always shown, the counter going up with each call (an unused tool is a faint `×0`). A chip's chevron opens its calls' summaries and results, one popover at a time. The orchestrator's own chips sit below its ring.
- Node states: idle (dim metal border, dotted spoke), working (metal border that sheens, raised above its neighbours inside a strong green halo that pulses; its job arrow is a dark green metal tube with a shiny head and balls of light running to the agent), done (metal border, solid arrows), needs input or failed (dashed warn border and a dashed warn result arrow). Reduced motion stops every animation; the working glow stays.
- The stage fits the panel's width; "−", "Fit" and "+" buttons zoom it, and the graph area scrolls to pan.
- The "Now:" line (the latest step) sits above the graph; the orchestrator's plan (steps ticked off) sits under it. Nodes are not clickable.
- 2D only: a tilted 3D view was tried and dropped.

## Theme

**Sage** (owner's choice, D-021). This section is the source of truth for all UI work. Reference mockup: the "F · Sage star graph" artboard of the [design canvas](https://claude.ai/artifact/MarT99t2sqVgQzuzdrTaX6) (private to the owner).

- **Mood:** calm, light and editorial. No neon, gradient washes or emoji. Only the agent graph uses metal borders and a glow on the working agent (D-021).
- **Type:** Inter for the UI; IBM Plex Mono only for tool names (`web_search`). The UI never names the model an agent uses (D-032).
- **One tokens file:** every colour (and other theme value: fonts, radii) is defined once in a shared frontend file (e.g. `src/theme.ts`) under the token names below, and components only reference those names, never a raw hex. Changing the theme means editing that one file.
- **Owner's palette:** `#BAD6B5`, `#88B586`, `#6C9F6D`, `#4B8352`. The three lighter greens fail contrast as text, so they are used only for lines, rings and tints. `#4B8352` is just under 4.5:1 on white, so text and buttons use it deepened to `#3E7045`.

| Token | Value | Use |
|---|---|---|
| bg | `#F7FAF6` | Page |
| panel | `#F1F6EF` | Side panels, chats sidebar |
| floor / grid | `#E8F0E6` / `#DCE8D9` | Graph background and its 32 px grid |
| card / cardBorder / line | `#FFFFFF` / `#C9DCC5` / `#DDE8DA` | Cards and dividers |
| ink / body / muted | `#18221A` / `#34413A` / `#56635A` | Text |
| accent / accentSoft | `#3E7045` / `#E1EEDD` | Buttons, active state, live tag; halo around active nodes |
| hub | `#2E5234` (text `#FFFFFF`, subtext `#BAD6B5`) | The orchestrator node |
| edge / edgeFaint | `#6C9F6D` / `#88B586` | Graph arrows: done / still to come (dashed) |
| ring | `#BAD6B5` | Dashed ring around the orchestrator |
| warn / warnText | `#B4651E` / `#9A4A14` | Failed check (dashed arrow) and its text |
| metalDark / metalDeep / metalBright / metalShine / metalLight | `#132817` / `#17301D` / `#9CC79A` / `#F2FAF0` / `#4B8352` | Graph only: metal borders, the live arrow's tube and shiny head |
| metalShadow / metalMoss / metalPale / metalNight | `#142A19` / `#5E9363` / `#A9CDA6` / `#1E3B25` | Graph only: the other stops of the metal border |
| metalDim / metalDimMid / metalDimPale | `#9DB99E` / `#8FAE90` / `#D3E3CF` | Graph only: an idle agent's dim metal border |
| hubTop / hubBottom | `#335C3B` / `#23412A` | Graph only: the orchestrator's fill (its subtext stays at 4.5:1 or more on both) |
| ballCore / ballMid / ballEdge | `#FFFFFF` / `#DDF8D6` / `#9ED89A` | Graph only: the balls of light on the live arrow |
| gradients: metal / metalDim / hub | built from the metal colours | Graph only: card borders (working and done / idle) and the orchestrator's fill |
| shadows: card / hub / glow / tube / ballGlow | soft ink shadows; a layered green halo (dark ring, inner glow, two widening blooms); pale green halo | Graph only: card and hub depth, the working agent's glow, the live tube's shadow, the balls' glow |

## UI checklist (per screen)

- [ ] Purpose clear within ~10 seconds; primary action obvious.
- [ ] Agent activity visible while work runs.
- [ ] Loading, empty, error and success states designed.
- [ ] Matches the theme; spacing, type and color consistent.
- [ ] Works at laptop width and doesn't break on tablet or mobile.
- [ ] No placeholder text, lorem ipsum, dead links or console errors.
