# Rubric, rules and compliance checklist

Sources: the organizers' updated kickoff slides ([official/](official/), read 2026-11-27) and https://ssi-ai-hackathon.vercel.app/rules, /use-cases, /submit (crawled 2026-11-26). **The slides win where they differ. This doc is the scoring source of truth.**

## Evaluation

- **Evaluators:** technical and commercial stakeholders. They open each live entry from the portal, try it, and score it. The latest submission is evaluated. Evaluation runs over the weeks after the deadline; winners mid-December.
- **Two steps:**

### Step 1: the filter (pass/fail, before any scoring)

"Pass every check, or the entry is out before scoring." Each check and how we meet it:

| Check | How we meet it |
|---|---|
| Your own individual work | Owner + Claude Code only (D-012) |
| Live on a public URL | Production URL, no login (D-007) |
| **Works end to end** | Every visible flow completes on the deployed app; hide anything that doesn't |
| No client or internal data | Public or made-up data only, including seeds and screenshots |
| Safe AI-agent settings | Claude Code in Accept Edits mode |
| **App stays up, no crashes** | Errors are contained and shown kindly; budget and limits can't take the app down until mid-December |
| No API key in the code | Env vars only; repo and history scanned for `sk-` |
| Agentic, not a single prompt | Agents plan, call tools and act on results |
| **Public GitHub repo that matches the app** | Deploy only from the repo; production freeze after submission (D-006) |

### Step 2: five criteria, 1–10 each, total /50, all equal

| # | Criterion (official wording) | Official question | How A-SDR earns it |
|---|---|---|---|
| 1 | Completeness (including multi-agent orchestration) | "Does it work end to end? Multi-agent orchestration counts here. Agent handoffs." | Every shipped flow works end to end on the live URL. Agents have distinct roles, hand work to each other, use real tools/APIs and check each other's results. **The orchestration is visible** in the UI and in an architecture diagram in the repo. |
| 2 | Technical execution | "Clean build, sensible agents, API key kept out of the code." | Clean, readable public repo; sensible agent boundaries; no secrets in git history; graceful errors; capped loops; deliberate model choice (Sonnet vs. Haiku). |
| 3 | Creativity & uniqueness | "Is the idea fresh and specific?" | A clear, specific angle beyond "AI SDR" (OQ-8). |
| 4 | Business value | "Would someone at SSI or a client actually use it?" | Solves a specific SDR/marketing pain; output is good enough to send or post; value stated in-app. Commercial evaluators judge this. |
| 5 | Presentation & live product | "Live, public and easy to demo." | No login, self-explanatory first screen, fast path to a wow moment, polished UI. |

**Scale:** 1–3 weak (major gaps) · 4–6 adequate (meets it, clear room to improve) · 7–8 strong (meets it well, minor gaps) · 9–10 outstanding (an exemplary entry on this criterion). **Aim for 9–10 on every criterion.**

### Winning moves (slides) and other organizer guidance

- "Get **one agent flow working end to end** first, then add agents and polish."
- "Give agents **distinct roles** that hand work to each other and check each other."
- "**Show each agent's steps** in your app or using an architecture diagram in the repo, so evaluators see the orchestration." We do both.
- "Solve a **specific problem** someone at SSI or a client really has."
- "Keep it **live and working** through judging, and **save some budget** for it."
- Site: agents must "plan, call tools or APIs and act on the results … not a single prompt"; "the more real work your agents do (planning, using tools, checking each other's results), the stronger your Completeness score".
- Suggested patterns: **pipeline**, **parallel** agents plus a combiner, **critic loop** (worker ↔ critic, with capped rounds).

## Four must-haves

1. **Build an agentic AI solution:** agents that plan, call tools and act on the results, through the LiteLLM key. Not a single prompt. "Multi-agents score higher."
2. **Public or made-up data only:** never client, customer or internal company data.
3. **Live on a public URL:** a working app evaluators can open and use, with no login. Vercel recommended; any host with a public URL works.
4. **Working end to end:** one agent flow working end to end, then add agents, tools and polish. Show each agent's steps in the app.

## Five rules and guardrails

1. **Individual work:** one entry per person, own repo, deployed from own account.
2. **Public GitHub repo:** with the code and any supplementary docs for the app.
3. **Protect the API key:** env vars only; never committed. If it leaks, tell the organizers immediately (deleting the file isn't enough; git keeps history).
4. **Safe AI-agent settings:** Accept Edits mode, not full auto ("real company credentials sit on these laptops").
5. **App stays up through judging:** it doesn't crash and stays live for the whole judging period.

**Game over:** "Breaking a rule or missing a must-have can take an entry out of the running. Unsure? Ask the organizers first."

## Pre-submit compliance checklist

Run this before the submission. Items marked **[F]** also apply to each finished feature.

**Live product**
- [ ] Production URL (on Vercel, the short `<name>.vercel.app`, not a per-deployment link) opens in a private/incognito window with **no login**.
- [ ] **[F]** The main flow works end to end there, on the deployed build.
- [ ] **[F]** No crash paths: no input, API failure, rate limit (60/min) or exhausted budget can take the app down or leave a dead screen.
- [ ] Latest deployment is live and healthy.
- [ ] A first-time visitor understands what A-SDR does and what to click within ~10 seconds.
- [ ] Sample or seeded inputs let a judge try it without preparing anything, with the seeded demo data intact (D-009).

**Multi-agent and completeness**
- [ ] **[F]** Each agent's steps, handoffs, tool calls and critic verdicts are visible in the UI.
- [ ] Architecture diagram in the repo (README) shows the agents, handoffs and tools.
- [ ] At least one flow shows ≥2 agents with distinct roles handing work to each other.
- [ ] Agents call real tools/APIs and act on the results (not one big prompt).
- [ ] At least one check step (critic/verifier) that can send work back.
- [ ] **[F]** No half-built features visible: hide or remove anything that doesn't work.

**Technical execution and safety**
- [ ] Search the repo and its git history for `sk-` and other key patterns: nothing found. `.env*` files are in `.gitignore`.
- [ ] **[F]** LiteLLM (and every third-party API key) is used only in server code; no secret in any `NEXT_PUBLIC_*` variable. The base URL is in env vars, not the repo.
- [ ] **[F]** Loops and agent rounds are capped; rate-limit errors retry with backoff.
- [ ] **[F]** No request exceeds the host's time limit; long runs show progress.
- [ ] **[F]** Errors show a friendly message, never a stack trace or a blank screen.
- [ ] The live app was deployed from the public repo's current `main` (the repo matches the app).
- [ ] Only public or made-up data in the app, seed data, screenshots and repo.
- [ ] README explains what it is, the agents, and how to run it, with no secrets. Supplementary docs (docs/, slides) are in the repo.

**Submission** (fields and steps: [hackathon.md](hackathon.md#submission))
- [ ] Submitted with the same SSI email used to register.
- [ ] Repo is public and its code is visible from a private window.
- [ ] Project summary ≤600 characters: what it does and **how the agents work together**, then the 1–3 standout points.
- [ ] **Budget:** enough of the $25 LiteLLM budget (no refills) and any paid API credits remains to keep the app working **until winners are announced (mid-December)**; checked weekly.
- [ ] After the final submission: production freeze ([workflow.md §9](workflow.md#9-deadlines-and-the-production-freeze)).
