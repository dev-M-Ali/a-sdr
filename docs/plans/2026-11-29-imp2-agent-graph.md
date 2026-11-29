# IMP-2: the agent graph as a metallic star (artboard F): plan

**Status:** approved by the owner on 2026-11-29; independently reviewed (changes at the end).
- **Branch:** `Improvement-1-agent-graph`, in the worktree `.claude/worktrees/improvement-1-agent-graph`, cut from `M5-timers` at 7702c96, because it needs M5's `schedule_timer` events.
- **Roadmap row:** IMP-2 (IMP-1 is Sandbox mail); its tasks are IMP2-T1…T6.
- **Plan file:** `docs/plans/2026-11-29-imp2-agent-graph.md`.

## TL;DR

**Goal:** rebuild the "Agents at work" graph to match artboard F:
- **A fixed five-slot star:** the orchestrator in the centre, and every built agent always on screen in its own slot, with arrows that meet the cards.
- **Metal and glow:** dark metallic green borders, a glow on whichever agent is working, and a dark green job arrow with a shiny head and balls of light moving along it.
- **Tool chips:** each agent's tools always sit under it as chips (`web_search ×2`); the counter goes up with each call, and a chevron opens the call details.
- **Timers:** a lighter "Timers" node for M5's tool.

Frontend only; no backend, contract or event change.

**Rubric criteria served:**
- **Presentation & live product:** the signature visual (ui.md principle 1). Today its arrows don't meet the cards, and the tool boxes are long text.
- **Completeness:** the orchestration is scored from what judges see. The star of D-018 and every tool call become readable at a glance.

**High-level flow**
```
chat state (reducer unchanged: plan, tools[], handoffs[], running, writing)
 └─ graphModel(state)            pure: one entry per slot
     ├─ orchestrator: active?, "plan step k of n", own chips (web_search ×n)
     ├─ Lead Finder (top) · Competitor Analyst (upper-left) · Emailer (upper-right):
     │    state = latest handoff (idle if none), latest job/result, jobs count,
     │    chips = its tools in a fixed order, each {count, running, failed, calls[]}
     ├─ Timers (lower-left, light pill): schedule_timer calls
     └─ lower-right: kept for M7's Social Media Creator, not rendered
 └─ graphGeometry               pure: one 480-wide stage; card boxes, arrows (ring → card edge),
                                 label and chip boxes; tests prove no overlaps
 └─ GraphPanel                  "Now:" line · stage scaled to the floor · plan list
     ├─ cards: metal border; glow + sheen while working
     ├─ arrows: idle dotted · working = metal tube + balls · done = solid pair · warn = dashed
     ├─ chips → one popover open at a time (outside the scaled layer, full-size text)
     └─ fits the floor's width by default; − / Fit / + buttons zoom (0.6–1.6), the floor scrolls to pan
```

**Decisions you approve with this plan:**

| ID | Decision |
|---|---|
| D-021 (edited in place, no new ID) | Gains: **"The agent graph alone uses metal and glow"**: dark metallic green borders, a soft breathing glow on the working agent, and a dark green job arrow with a shiny head and moving balls of light (owner, 2026-11-29). The rest of the UI stays flat. With reduced motion, the animations are off and the working agent keeps a static glow. |
| D-025 (edited in place, no new ID) | Gains: **"The graph is a fixed star of five slots"**, with zoom buttons:<ul><li>Every built agent is shown from the start, idle until it gets a job.</li><li>One node per agent: a second job updates it ("done · 2 jobs"), and the earlier output stays in the chat.</li><li>Tool calls are chips with counters under the agent that made them; a chip's chevron opens the call details, and the nodes themselves stay unclickable.</li><li>Timers is a light tool node.</li><li>**The M7 slot stays empty until the Social Media Creator is built** (principle 6).</li></ul> |
| ui.md (edited in place) | **Mood line (55):** "No neon or gradient washes. Only the agent graph uses metal borders and a glow on the working agent (D-021)."<br>**Layout graph bullets (46–48):** rewritten to match D-025, and the "Node states" line rewritten (working = glow and sheen, idle = dim metal with a dotted spoke).<br>**Reference mockup:** artboard F.<br>**Theme table:** gains the new tokens. |
| Merge order (owner queue) | M5 merges first. This branch then merges `origin/main` into itself (no rebase), and its PR follows. M9 comes after both. |

## What changes for the visitor

| Today | After |
|---|---|
| Orchestrator on the left, agents stacked on the right, text arrows that don't meet the cards | Fixed star; arrows run from the hub's ring to each card's edge |
| An agent appears only once it gets a job; two emails make two Emailer nodes | Every built agent is on screen from the first visit, idle until used; one node per agent, with a jobs count |
| One box per tool call with its full text; at most 4 per agent | One chip per tool: `lead_lookup ×1`, `web_search ×3`. A running call pulses the chip's ring; a failed call adds a warn dot. The chevron opens each call's summary and result |
| The working agent has an accent ring | Every card has a metal border. The working card glows and sheens, and its job arrow is the metal tube with balls running out to the agent |
| `schedule_timer` is an orchestrator box | A Timers pill (clock icon, "Timers", mono "tool") with a `schedule_timer ×n` chip whose popover shows the label and local due time; its spoke turns solid once used |
| "Now:" line at the bottom of the plan card | "Now:" line just above the stage, so it stays visible on short screens; the plan list stays below |

**Kept:** the heading, the plan list, no model names (D-032), the warn styling for "needs input" and "failed".

**From F, left out:**
- **The "Live · 0:42" clock.** Events carry no timestamps, so after a refresh it would restart and mislead.
- **The Emailer's `web_search ×0` chip.** The Emailer has no tools, so it gets no chips.

## Design detail

### Registry (`frontend/src/components/graph/agents.ts`)

```ts
SUBAGENTS = [
  { id: 'lead_finder',        name: 'Lead Finder',        slot: 'top',        tools: ['lead_lookup', 'web_search'] },
  { id: 'competitor_analyst', name: 'Competitor Analyst', slot: 'upperLeft',  tools: ['web_search'] },
  { id: 'emailer',            name: 'Emailer',            slot: 'upperRight', tools: [] },
]
TIMERS = { slot: 'lowerLeft', tool: 'schedule_timer' }
ORCHESTRATOR_TOOLS = ['web_search']   // its tools other than schedule_timer
// lowerRight: M7 adds one line here.
```
- **Unknown tool names** on a known agent become extra chips, so nothing is hidden.
- **Unknown agents:** the frontend and backend ship from one repo and deploy together, so this can't happen in practice; the model ignores them and the code says so in one line.

### Model (`graph/graphModel.ts`, pure)

`graphModel({ running, writing, plan, tools, handoffs })` returns:
- **Orchestrator:**
  - `active`: running, and no subagent is working.
  - `sub`: "plan step k of n", otherwise today's text.
  - `chips`: its own tools.
- **Each subagent:**
  - `state`: `idle | working | ok | needs_input | failed`.
  - `job` and `result`: from the latest handoff.
  - `jobs`: how many handoffs it got.
  - `chips`: each `{ tool, count, running, failed, calls }`, where `calls` holds summary, result and status. Failed calls are counted.
- **Timers:** `used` and its chip.
- **`now`:** today's `latest()` logic, moved here unchanged.

Counters are per run: the reducer already clears `tools` and `handoffs` on each `user_message`, and a replay rebuilds them.

### Geometry (`graph/graphGeometry.ts`, pure)

**Layout pass first (IMP2-T2):**
- **Size:** I redraw F at the real size, a stage 480 units wide (about 560 tall).
- **Canvas:** it goes on the canvas as artboard F′, which I send you; I carry on unless you object.
- **Code:** the coordinates are copied into `graphGeometry.ts`.
- **Why 480:** that is the real space inside the floor:
  - 436 px at 1280 wide, 479 px at 1366 and 516 px at 1440 with the sidebar open;
  - about 530 px with the sidebar closed at 1280.

**Constraints the layout must meet, each covered by a test:**
- Every arrow starts on the ring and ends on its card's border (within 0.5 units), and is at least 70 units long.
- The two arrows of a pair are 14 units apart (±7 along the normal).
- No card, hub, chip row, arrow label or the orchestrator's chip row overlaps another. The orchestrator's chips get a fixed spot below the ring, on a short stem, centred between Timers and the empty M7 slot.
- Text is at least 11 px at scale 1. Agent names are 13.5 px semibold and fit their card ("Competitor Analyst" included).
- The hub's subtext meets 4.5:1 contrast where it actually sits on the hub gradient. The gradient's top gets darkened if needed.

### Fit and zoom (owner, 2026-11-29: "simple buttons will do")

**Fit by default:** the stage opens scaled to fit the floor's width, `fit = clamp(innerWidth / 480, 0.6, 1.2)`, measured with a `ResizeObserver` on the space inside the floor.
- On a 13" laptop with the sidebar open (about 436 px inside the floor), fit is 0.91.
- On a phone (about 330 px), fit is 0.69.

**Zoom buttons:** three small buttons in the floor's top-right corner: **−**, **Fit** and **+**.
- Each step is 0.1, between 0.6 and 1.6.
- `aria-label`s: "Zoom out", "Fit to panel", "Zoom in". Each button is disabled at its limit.
- **Zoomed past fit:** the floor scrolls in both directions, to pan.
- **Panel resize:** while you haven't zoomed, the stage follows the panel's width. Once you zoom, your zoom stays until you press Fit. It is kept per page load only, with no storage.

**Scaling:**
- The stage sits in a wrapper sized `480z × Hz`, with `transform-origin: top left`, so the layout box (and the scrolling) matches what you see.
- Popovers render outside the scaled layer, placed at the chip's point × z, so their text stays full size at any zoom.

**One layout everywhere:** with zoom, there is no separate compact list (less code, one set of tests). **Without a measurement** (jsdom, or before the first measurement), the zoom is 1.

### Rendering (`GraphPanel.tsx`, `graph/Arrow.tsx`, `GraphPanel.module.css`)

**Cards:**
- `background: linear-gradient(var(--card), var(--card)) padding-box, var(--gradient-metal) border-box; border: 2px solid transparent`.
- **Idle:** the same with `--panel` and `--gradient-metal-dim`.
- **Working:**
  - The border sheens (`background-size: 100% 100%, 220% 100%`, with the background position animated).
  - The glow sits on a `::after` that carries a fixed `--shadow-glow` and animates only its opacity ("breathe").
- **Needs input and failed:** keep today's dashed warn border.
- **Hub:** `--gradient-hub` fill with the metal border.

**Arrows:** each one is drawn as `<g transform="translate(x0 y0) rotate(θ)">` around a horizontal line of length L. So the tube gradient (across its 5-unit thickness), the shiny head and the ball keyframe (`translateX(0 → L)`, fading out before the head) are the same for every arrow, and the only thing that differs per arrow is `--len`.
- **Working:** two balls, the second one half a cycle behind. The result arrow is dashed `--edge-faint`.
- **Done:** a solid `--edge` pair.
- **Warn:** the result arrow is dashed `--warn`.
- **Idle:** a single dotted spoke in `--ring`, with no labels.
- **Labels:** JOB and RESULT, clamped to two lines, inside the label boxes the layout pass sets.
- **Ids:** gradient ids come from `useId()`.

**Chips:**
- A **×0 chip** is faint, dashed text, not a button.
- Otherwise the chip is a `<button aria-expanded aria-controls>` whose chevron rotates when open.
- **The popover:**
  - It lists every call, latest first, as plain text. The caps are low (at most 4 searches, 3 Lead Finder searches, 3 timers per run), so there's no "+n earlier".
  - Only one is open at a time. Escape or an outside click closes it and returns focus to the chip.
  - It opens upward when there's no room below (the Timers chip).

**Accessibility:**
- Each chip list is `aria-label="<Agent> tool calls"`.
- An sr-only line per card gives its state and job.
- The SVG is `aria-hidden`.

**Reduced motion:** the breathe, sheen, ball and chip-ring animations are off. The working card keeps its glow at full opacity.

**Safety net:** `GraphPanel` sits inside a small error boundary. If the graph throws while rendering, the boundary shows a plain line ("The graph couldn't be drawn; the chat still works."), so it can't blank the app ("app stays up").

### Theme tokens (`frontend/src/theme.ts`)

- **`colors`:** `metalDark`, `metalDeep`, `metalBright`, `metalShine`, `metalDim`, `ballCore`, `ballMid`, `ballEdge` (F's values).
- **New `gradients` group:** `metal` (F's 115° eight stops), `metalDim` and `hub`. `themeVariables` emits them as `--gradient-*`.
- **`shadows`:** `glow` and `ballGlow`.
- **Tests:** `theme.test.ts` checks `--gradient-metal`, and the raw-colour test keeps CSS free of hex and rgba values.

## Tasks

| ID | Task | Files | Check |
|---|---|---|---|
| IMP2-T1 | Docs: this plan into `docs/plans/`; ui.md edits; D-021 and D-025 edited in place; roadmap IMP-2 row "doing"; owner-queue rows (merge order; `.env.local` into the worktree for one live run); the live test chat added to the M9 "delete test chats" carry-over | docs/ | The owner's approval recorded in the plan header |
| IMP2-T2 | Layout pass (artboard F′ at 480) → `agents.ts`, `graphGeometry.ts`, `graphModel.ts`, tokens; tests first | frontend/src/theme.ts, frontend/src/components/graph/ | **Geometry:** the constraints above. **Model:** idle start; counters per tool and per run; two handoffs → one node with "2 jobs"; a failed call counted and marked; an unknown tool → an extra chip; Timers from `schedule_timer`; the orchestrator's chips leave it out |
| IMP2-T3 | `GraphPanel` rewrite, `ToolChip`, `Arrow`, zoom buttons, CSS and keyframes, error boundary | frontend/src/components/ | **Component tests:** built agents idle on an empty chat; zoom −/+ change the stage scale, stop at their limits, and Fit resets; `web_search ×2` after two calls; a popover opens with both summaries, Escape closes it and focus returns; a ×0 chip isn't a button; no Social Media Creator; the `Now:` text is unchanged; a forced throw shows the fallback |
| IMP2-T4 | Browser check | same | Local run (ports 8010/5180). Replays show the idle and done states at no cost. **One live cheap run** on a starter domain (lead cache hit, no Hunter credit; needs `.env.local`) shows working: tube, balls, glow. Screenshots at 1280, 1366, 1440 (sidebar open and closed), 1920, 768 and 375 wide, a 768-tall laptop, zoomed in and out, and reduced motion; sent to you |
| IMP2-T5 | Gates, independent code review, push | any | All frontend gates pass (backend gates once too) |
| IMP2-T6 | After M5 merges: merge `origin/main` in, re-run the gates, check that M5's changes survived, PR | any | You merge; Vercel deploys; then `scripts/smoke.py`, and your sign-off on the live graph |

**Not touched:** the backend, the event contract (`docs/agents/`), the reducer, ChatPanel, the timers UI.

## Risks

- **M5 polish (M5-T9) also touches `frontend/`.** The likely shared file is `theme.ts` (additive). If M5 edits `GraphPanel.*`, I carry its change over at IMP2-T6.
- **Readability at 480 units:** the IMP2-T2 artboard and the IMP2-T4 screenshots are your checks that the denser star still reads like F.
- **The live run** spends a little budget (the cheap model, one job) and leaves a test chat in the shared list. Both are noted in IMP2-T1.

## Verification

1. `frontend/`: `npm run lint`, `npm run typecheck`, `npm test`, `npm run build`.
2. Browser check (IMP2-T4) at every listed width:
   - no overlaps;
   - arrows meet the cards;
   - popovers open and close and stay on screen;
   - Fit, zoom and scroll-to-pan work, including on a 375 px phone.
3. An independent code review by a fresh subagent before the PR.
4. After the merge and deploy: `uv run python scripts/smoke.py --frontend <url> --backend <url>`, then your sign-off on the live graph.

## Independent review: what changed

A fresh reviewer read this plan, the code and artboard F.

**Applied:**
- **(High) The stage was too wide for the real panel.** It is now 480 wide and sized to the measured space inside the floor. On your request, zoom buttons replace the compact list the reviewer suggested.
- **(High) There was no room for the side arrows and labels.** A layout pass now comes first, with arrow-length, overlap and text-size tests.
- **The card border CSS was invalid:** a plain colour isn't allowed in a non-final background layer. It now uses `linear-gradient`.
- **The orchestrator's chips had no place.** They have a fixed spot now.
- **Scaling:** the wrapper takes the scaled size, and popovers sit outside the scaled layer.
- **Tests in jsdom:** they don't need `ResizeObserver`; with no measurement, the zoom is 1.
- **An error boundary** for the "app stays up" check.
- **ui.md is edited in place** (Mood and Node states) instead of stacking an exception on it.
- **Merge:** `main` is merged in instead of rebasing, and the merge order is agreed (workflow §6). D-021 and D-025 are edited in place, so no decision IDs need reserving.
- **A replay can't show the working state** (`run_finished` marks working calls failed), so one live cheap run is planned, with its prerequisites.
- **Simplifications:**
  - Arrows are drawn in a local frame.
  - The glow animates only its opacity.
  - The unreachable "+n earlier" and "+n more" are dropped.
- **Smaller fixes:**
  - The hub contrast check.
  - Popover focus return and opening upward.
  - The empty M7 slot and "one node per agent" moved into the decisions table.
  - The "Now:" line moved above the stage.
  - One ID scheme (IMP-2).

**Rejected:** "artboard F lives only in a scratchpad". It has been published to the design canvas artifact since version 28, which ui.md links.

## Built: what differed from the plan

- **No artboard F′.** The 480-wide layout was tuned in the real app against the geometry tests (arrows meet the ring and cards, nothing overlaps), and the owner got screenshots instead.
- **No live run for the working state.** A throwaway mock backend outside the repo replayed made-up chats, one never finishing, so the working look (tube, balls, glow) was checked at no cost; O-42 is no longer needed for that.
- **Chips are inline in `GraphPanel.tsx`** (no `ToolChip.tsx`).
- **Text sizes are checked in the browser, not by a test** (jsdom has no layout). At the 13" fit (about 0.86–0.91) chip and label text renders at about 10 px; the zoom buttons enlarge it.
- **Independent code review, applied:**
  - the fit only changes, and closes a popover, when the zoom really changes (stable scrollbar gutters, floored width);
  - a popover from an earlier run never shows again;
  - a job that ended without a result says "didn't finish";
  - the tube's dark shadow and the ball's off-centre highlight from F;
  - JOB/RESULT tags at 11 px;
  - the "Now:" line inside the error boundary, which retries on new events;
  - room for the glow at the stage's edges;
  - wider chip rows;
  - named tokens for every metal stop;
  - Escape refocuses the chip only if focus was still there;
  - chips read "web_search, 2 calls";
  - tests for the live tube, the stale popover, an outside click and "didn't finish".
- **Code review, rejected:** none. **Owner, 2026-11-29:** idle agents keep F's pale metal border; only working and finished agents get the dark metal.
