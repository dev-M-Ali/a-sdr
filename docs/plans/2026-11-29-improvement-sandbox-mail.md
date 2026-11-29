# Improvement: "Sandbox mail", the agents send emails into a sandbox client

## TL;DR
- **Goal:** the app and its agents say the Emailer **sends** each email to **Sandbox mail**, the in-app sandbox email client (today's Outbox page, renamed by the owner). Today every surface says "saved … never sent" and the main agent calls the email a "draft", so the outbox looks like a table of drafts.
- **Rubric:** Presentation & live product (the flow reads as a finished SDR send); Business value (a real product swaps the sandbox send for a real send API); Completeness (nothing looks half-built). Trust: every send message still makes clear that no real inbox is reached.
- **Scope:**
  - Unchanged: no real sending, no new tool, no dependency; the route `#/outbox`, the API `/api/outbox` and internal names stay. The old name still shows in the address bar.
  - Changed: copy in the UI, prompts, tool results and docs; one eval check; and, as the owner asked, rules are edited in place instead of stacking amendments.
- **One term everywhere:** "sent to Sandbox mail", and "no real inbox reached" where trust needs it.

## Flow
1. Set up the worktree.
2. UI copy: rename to "Sandbox mail"; the email-card status becomes "Sent to Sandbox mail".
3. Agent-facing text: Emailer summary, compact history, `emailer` docstring, both prompts.
4. Eval check: an email that was saved must not be called a draft or "not sent".
5. Docs: rules edited in place (D-034, D-023, workflow §6, O-11, the decisions.md header), contracts, ui.md, vision.md, engineering.md, README, roadmap.
6. Tests, gates, a deliberate eval subset, a UI check, an independent code review, push. The owner opens the PR (O-27).

## Context
D-034: "no email leaves the app", with a notice that emails are "never sent". The rule stays; the framing changes. The owner's intent is a **sandbox email client**: the send step is real in the flow, delivery is simulated, and nobody is disturbed. A future real send would replace the sandbox send. It would also need the user's approval (vision principle 4) and a code-enforced allow-list (engineering.md Security). A sandbox send is not an outward action, so principle 4 holds today. Where the bad wording comes from: "draft" from the prompt's example (`main_agent.md:78`); "nothing is sent" from `main_agent.md:12, 25`, the `emailer` docstring and the card footers.

## Setup and merge order
- `git worktree add .claude/worktrees/improvement-sandbox-mail -b Improvement-sandbox-mail origin/main`.
- The owner copies `.env.local` into the **worktree root** (Claude never handles it), since `config.py:15,33` reads `REPO_ROOT/.env.local`. Then run `uv sync` and `npm install`. Pick free ports if M3/M4 hold 8010/5180.
- **Two sessions are live:**
  - **M3** is in the main checkout (T8–T10). It has uncommitted edits to README, CLAUDE.md, `lead-finder.md` and GraphPanel, plus two roadmap commits that are not on `origin/main`.
  - **M4** is in its own worktree.
- **Merge order:** M3 closes → this branch merges `origin/main`, resolves conflicts and merges → M4 (its planned `origin/main` merge absorbs both).
- After each merge, grep for `never sent|nothing is (actually )?sent|saved in the outbox|draft to|Open the outbox|in-app outbox`.
- The owner tells both sessions to keep the new wording, and tells M4 to fold its "Amended by" notes into the original rows (D-023, D-003, D-049, the new rule below).

## UI copy (frontend)
| Where | Now | New |
|---|---|---|
| Sidebar (`Sidebar.tsx:34-35`) | Outbox · emails the agents wrote | **Sandbox mail** · emails the agents sent |
| Page (`OutboxPage.tsx:38, 41, 45`) | Outbox · "Emails stay in this app and are never sent. The outbox is public…" · Loading the outbox… | **Sandbox mail** · "A sandbox email client: the agents' emails are sent here instead of to real inboxes, so nobody is contacted. Sandbox mail is public: use made-up addresses." · Loading Sandbox mail… |
| Email card (`EmailCard.tsx:30-31`) | Saved in the outbox · never sent · Open the outbox | **Sent to Sandbox mail · no real inbox reached** · **Open Sandbox mail** |
| Empty chat (`ChatPanel.tsx:100`) | …saved in the outbox and never sent. | …and sends it to Sandbox mail, never to a real inbox. |
| Public notice (`ChatPanel.tsx:202`) | Chats, leads and the outbox… | Chats, leads and Sandbox mail… |
| Leads card (`LeadsCard.tsx:61`) | …public data · nothing is sent | …public data · emails go to Sandbox mail only |

Comments get the same framing: `EmailCard.tsx:6-12`, `events.ts:51`, `OutboxPage.tsx:16`, `client.ts:51`.

## Agent-facing text (backend)
- `app/agents/emailer.py:257`, the summary: `Checks passed (…). Sent to Sandbox mail: "subj"` (well under the 200-character limit). Also update the docstring at `emailer.py:5`.
- `app/runs.py:273`, the compact history: `(The Emailer's email to X went to Sandbox mail: "subj")`, so it can't read as a real send to X.
- `app/agents/main_agent.py:182`, the docstring: "…code checks it and sends it to the app's Sandbox mail; it never reaches a real inbox."
- `prompts/main_agent.md`:
  - line 12: "You can't contact anyone for real. … code sends the Emailer's emails to Sandbox mail, the app's sandbox email client; they never reach a real inbox."
  - line 25: "…the cards already show the email went to Sandbox mail…". Add: "An email that passed the checks was sent to Sandbox mail, not drafted: don't call it a draft or say nothing was sent."
  - line 78, the example: "Saved the brief on Acme Pay, a possible fit, and the Emailer's email to jo@example.com is in Sandbox mail."
- `prompts/emailer.md`:
  - line 13: "Code adds the address and sign-off and sends the email to the app's Sandbox mail; it never reaches a real inbox."
  - line 37: "…the outbox shows it" → "…Sandbox mail shows it".
  - `EmailDraft` and the gate's "draft" wording stay: the email is a draft until the gate passes.
- `api.py:85`: the docstring only. `.env.example:49`: the comment says "Sandbox mail".

## Eval check
`backend/evals/main_agent.py`:
- Add the check inside `_clean_email`, which every email-saving case calls (6, 7, 9, 10, 12, 13). So it **runs only when an email was saved**, and a truthful "nothing was sent" in a no-lead branch passes.
- It fails when the reply says the email is a draft (whole word, so company names like DraftKings pass), or says it was "nothing … sent", "not sent" or "never sent". A phrase followed by "to a real" or "to any real" (inbox) passes.

## Docs, edited in place (owner: no stack of superseding rules)
- **`docs/decisions.md` header (line 3):** add "Change a decision by editing its row in place (update the text and add the date); don't add 'Amended by' notes or new decisions that supersede it." This records the owner's standing rule.
- **D-034:** rewrite in place. No email leaves the app; a checked email is **sent to Sandbox mail**, the in-app sandbox email client, which says no real inbox is reached; a real send would need the user's approval and an allow-list; the outbox is the saved `email` events. That last point folds in its stacked "*(The outbox is the saved `email` events…)*" note and fixes "outbox table". Add the owner's 2026-11-29 reason.
- **D-023 + `docs/workflow.md` §6:** rewrite for parallel sessions:
  - Each session works in its own worktree and branch, and edits the roadmap and decision log on that branch.
  - Decision IDs are reserved ahead when sessions overlap.
  - Merge order is agreed up front; the later branch merges `origin/main` and resolves the conflicts.
  - Overlapping files are allowed under that order; this replaces "one writer per area".
  - Contracts are updated first, and `.env.local` is copied to the worktree root.
- **`docs/roadmap.md`:**
  - O-11 (line 28): "send" is a sandbox send to Sandbox mail.
  - The NOW line and a task row. The M2 row stays, as history.
- **`docs/vision.md:32`:** Sandbox mail. Leave principle 4 (line 49) as it is; the D-034 edit states that a sandbox send isn't an outward action.
- **Contracts** (covered by this plan's approval):
  - `docs/agents/emailer.md` (6, 11, 27, 68–69, 92, changelog)
  - `lead-finder.md` (6, 79 to match the leads card's new text, 90)
  - `main-agent.md` (34, 113, the eval section with the new assertion, changelog)
  - `docs/agents/README.md:10`
- **Also:** `docs/ui.md:42`, `docs/engineering.md:91` (the rule stays; "sending" is a send to Sandbox mail), `README.md:8, 27-28`.
- **Memory:** save the feedback "edit rules in place, no superseding chains".

## Tests
- `OutboxPage.test.tsx:22-38` and `LeadsCard.test.tsx:35`: new texts and test names.
- `test_emailer.py`: the success summary says "Sandbox mail". `test_runs.py`: the compact-history line says "sent … to Sandbox mail".

## Verification
1. Quality gates (CLAUDE.md): ruff, ruff format, mypy, pytest, secret_scan; frontend lint, typecheck, test, build.
2. Evals: `uv run python -m evals.main_agent --cases 10,7`, the starter flow plus a seeded email follow-up.
   - It uses an in-memory database and costs about ten cents.
   - This is **a deliberate subset** of the 13 cases, under the budget rule. The prompt change only affects email wording; if both pass, stop.
3. UI: start the app locally and open an existing chat with an email. Check the card footer, then the Sandbox mail page and the sidebar. Take a screenshot.
   - Expected: the graph node still shows that old run's stored summary ("Saved: …"), because it is stored data. New runs show "Sent to Sandbox mail".
4. An independent code review (fresh subagent), then push. The owner opens the PR. After the merge and deploy, run the smoke test on the live URL.
