# UI and presentation

## Why the UI is a first-class feature

- Evaluators open the URL **alone**: the UI does the presenting, and first impressions shape how every criterion comes across.
- It feeds three criteria directly: **Presentation & live product** ("live, public and easy to demo"), **Completeness** (orchestration is scored from what is visible: "they can only score what they can see"), and **Business value** (outputs that look real read as useful).

## Principles

1. **Show the agents at work.** A live view of which agent is working, what it's doing, tool/API calls, handoffs between agents, and critic verdicts or revisions. This is the signature visual of A-SDR, not a debug panel.
2. **Self-demoing.** The first screen says in one sentence what A-SDR is, and the next click is obvious. Provide sample or seeded inputs (a demo company, a sample target market) so a judge can try a full flow without typing anything clever. Judges share one state (D-009), so the seeded demo data must stay presentable whatever earlier visitors did.
3. **Never look frozen.** Agent calls take seconds each. Stream output, show per-agent status and progress, and keep the screen moving.
4. **Outputs look like the real thing.** Emails render like emails, social posts like post previews (with the image), competitor analysis and campaign plans like a clean report.
5. **Every state is designed:** empty, loading, partial, error and success. No raw errors, stack traces or blank panels.
6. **Hide what isn't ready.** Unfinished features don't appear; no dead buttons or "coming soon" clutter.
7. **Fast first impression.** Meaningful content within seconds of opening the URL.
8. **Desktop-first, tablet and mobile safe.** Judges will most likely use a laptop, but nothing may break on smaller screens.
9. **One consistent visual system.** The same tokens, components and tone everywhere.

## Theme

**TBD: the owner will provide a rough theme.** Record it here (colors, typography, mood, references) when it arrives; it becomes the source of truth for all UI work.

## UI checklist (per screen)

- [ ] Purpose clear within ~10 seconds; primary action obvious.
- [ ] Agent activity visible while work runs.
- [ ] Loading, empty, error and success states designed.
- [ ] Matches the theme; spacing, type and color consistent.
- [ ] Works at laptop width and doesn't break on tablet or mobile.
- [ ] No placeholder text, lorem ipsum, dead links or console errors.
