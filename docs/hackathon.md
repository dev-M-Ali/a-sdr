# Agent-A-Thon 2026: event context

Sources:
- https://ssi-ai-hackathon.vercel.app (all public pages crawled end to end on 2026-11-26: home, use-cases, rules, guide including collapsed sections, register, submit);
- the organizers' updated kickoff slides, [official/Agent-A-Thon 2026 Kickoff Updated.pdf](official/) (18 slides, read 2026-11-27). **Where they differ, the slides win** (they're newer).

Scoring and rules live in [rubric.md](rubric.md); this doc covers everything else.

## The event

- **Organizer:** SSI (Strategic Systems International). **Purpose:** "Promote AI-driven development across SSI by building real agentic AI products", shipped live for leadership to evaluate.
- **Format:** one weekend, one builder, one multi-agent system. Individual entries only.
- **Judges:** technical and commercial stakeholders (slides; the site said "upper management"). They open each entry from the portal, try it, and score it (see rubric.md). There is no presentation slot: assume nobody is there to explain the app.
- **Registration:** closed 18 Nov. "You'll use the same email to submit your entry." The site advises setting up GitHub and Vercel early.

## Key dates (all PKT)

| Milestone | When |
|---|---|
| Registration | Mon 2 Nov → Wed 18 Nov 23:59 (closed) |
| **Kickoff / build starts / submit form opens** | **Fri 27 Nov 00:00** |
| **Submissions close** | **Mon 30 Nov 14:00** (moved from Sun 29 Nov) |
| Evaluation | Weeks after the deadline |
| Winners | Mid-December (approx.) |

- You can **resubmit as often as you like** before the deadline; the latest submission is evaluated. We submit once, at the end (D-010).
- The app must **stay deployed and working until winners are announced**. Judges open the live URL directly. Production is frozen after the final submission (D-006).
- The rules don't address pre-kickoff work. To be safe, pre-kickoff work is docs, planning and account setup only; application code starts at kickoff (D-005).

## Tools and platform

| Area | What the event provides or allows |
|---|---|
| Build tools | Cursor or Claude Code (licensed org-wide). Accept Edits mode. |
| Languages | JavaScript/TypeScript (Next.js) or Python (FastAPI or Flask, e.g. with LangGraph). |
| Agent frameworks | Optional. "Agents can be plain code"; LangGraph or the Vercel AI SDK are optional helpers. |
| Models | Claude, through a personal **LiteLLM** key (SSI's OpenAI-compatible gateway, used via the `openai` library). Two models; see below. |
| Hosting | Vercel recommended (free Hobby plan, auto-deploy on push to `main`). **Any public host works** (confirmed in the slides); the host is chosen in the tech round. Streamlit/Gradio only on hosts that support them (not Vercel). |

### LiteLLM

From the kickoff slides unless noted:

| Item | Value |
|---|---|
| Models | `claude-sonnet-5-5`: planning, reasoning, tool use. `claude-haiku` (Haiku 5.5): fast and cheap, for simple steps. **No image model.** |
| **Budget** | **$25 in total. It doesn't refill, and it must also cover judging** (live calls until mid-December). Development test calls spend it too. Claude Code / Cursor usage is separate. |
| Limits | **60 requests a minute** per key, shared by every judge using the app at once (D-009). The key is valid until about 29 Dec. |
| Base URL | In the slides and the organizers' email. It goes in an env var only, never in the public repo. |

- Env vars from the guide: `LITELLM_BASE_URL` (ends in `/v1`), `LITELLM_API_KEY` (`sk-…`), `LITELLM_MODEL`. The guide assumes one model. With two models we need a second variable; names are decided in the tech round.
- Keep the values exactly as sent, including the `/v1`.
- Check access with `curl.exe <LITELLM_BASE_URL>/models -H "Authorization: Bearer <LITELLM_API_KEY>"` (use `curl.exe` in PowerShell). It lists model **names** only; confirm the exact IDs and the behaviour with the test-call checklist below (T-005).
- **Secrecy (slides):** a `.env` file listed in `.gitignore` on the laptop, host env vars in production, never in the code or the repo. "A key in the repo can take your entry out of the running." Don't share it: whatever it spends comes out of your $25.
- The browser never calls LiteLLM: only server routes do. Anything named `NEXT_PUBLIC_*` is shipped to every visitor's browser.
- Anyone who finds the URL spends our budget. The organizers suggest "a simple passcode box in front of your app" as a stretch goal. We add no gate (D-007); the URL stays private until submission (D-010).

### First test call checklist (T-005)

Run once the values arrive, and record the results here. Items marked **[B]** block the agent design; do them on day 1. The others can wait. Background: [agent-design.md §4 and §6](agent-design.md#6-structured-outputs-and-the-litellm-gateway).

1. **[B]** Which model `LITELLM_MODEL` really is: check `/models` and the `model` field in a response.
2. **[B]** `tools` + `tool_choice: "auto"`:
   - `tool_calls` are returned, with arguments that parse as JSON and `finish_reason: "tool_calls"`;
   - a full round trip works (`role: "tool"` reply → the model continues).
3. **[B]** A 3-step tool loop, run twice:
   - once echoing each assistant message exactly as returned;
   - once rebuilding it from `content` + `tool_calls`.
   - Does the rebuilt version 400 (thinking blocks lost)? Which thinking fields does LiteLLM return?
4. **[B]** `tool_choice: "required"` and a named function: do they return a 400 (expected on Sonnet 5.5 / Opus 5.5)?
5. **[B]** `response_format` json_schema, alone and together with `tools`: does valid JSON arrive in `content`, with no stray `json_tool_call`?
6. **[B]** Effort:
   - Does `reasoning_effort` work, or does it map to `budget_tokens` (a 400 on 5.5 models)?
   - Can `output_config.effort` pass through `extra_body`?
   - Measure latency and output tokens at the default effort and at `low`.
7. **[B]** Without `max_tokens`, does a long JSON answer end with `finish_reason: "length"`?
8. **[B]** Token usage per call, and the shapes of the budget and rate-limit errors (for the fatal vs retryable split). Check that error bodies don't echo the key or the base URL into anything public.
9. Two independent lookups in one prompt: do parallel calls appear? Is `parallel_tool_calls: false` honoured?
10. Is `strict: true` enforced? Tempt the model with an off-enum value.
11. Streamed vs non-streamed tool arguments: are they identical?
12. `temperature` or another unsupported parameter: silently dropped or an error? (We don't send them anyway.)
13. A schema field named `reasoning`: refusal? How is it mapped (`finish_reason`, `content_filter`)?
14. Is `cache_control` honoured? Check the cached-token usage on a repeated prefix of at least 4,096 tokens.
15. Is `/embeddings` available? Is `retry-after` passed through?

## Platform limits

From the event guide, for Vercel's free plan (other hosts have different limits). They shape the architecture (scheduler, memory, long agent chains). The $25 budget and 60 requests/min (above) apply on any host.

| Limit | Impact on A-SDR | Mitigation (organizers' advice) |
|---|---|---|
| ~5 min per request; longer is cut off with a 504 | Long multi-agent chains in one request can fail | Run independent agents in parallel, or one agent step per request with the page driving the sequence |
| Nothing runs between requests; no memory kept | **No background jobs or in-process timers; no in-memory state.** Timers and memory need external services | Keep state in the browser or a database |
| Each agent call takes seconds | Six agents in sequence can take 30 s or more | Parallelise; **show progress so the app never looks frozen** |
| Every agent call spends budget | Loops multiply cost | Cap rounds and agent count; keep prompts short |
| Rate limits per key | Many parallel agents trigger "too many requests" | Moderate parallelism; retry after a short wait |
| 4.5 MB per request/response | Large uploads or inline images fail | Keep payloads small; store generated images externally |
| Files written to disk aren't kept | No local file storage | External storage |
| Python only: 500 MB bundle | No PyTorch/TensorFlow | Call models through LiteLLM |

## Deploy notes (from the guide)

- Repo on GitHub, **public** (evaluators read the code), with the code and any supplementary docs. `.env.local` stays local and gitignored.
- **Deploy only from the repo.** The filter checks for a "public GitHub repo that matches the app", so never deploy a local build that isn't pushed.
- Vercel: import the repo, add the three env vars in project settings, deploy. Every push to `main` redeploys; other branches get preview URLs.
- **Changing an env var requires a redeploy.**
- Debugging: build failures in Deployments → Build Logs; runtime errors in the Logs tab (`console.error` / `print`).
- `npm run build` locally reproduces Vercel build errors.
- Share only the short production domain; deployment-specific URLs can show a Vercel login wall to judges.

## Submission

On the portal's Submit page, **with the same SSI email you registered with**, before Mon 30 Nov 14:00 PKT:

| Field | Content |
|---|---|
| GitHub repo URL | Your own repo, which evaluators must be able to open |
| Live URL | The app's public production address, on Vercel (the short `<name>.vercel.app`) or any host |
| Project summary | Up to **600 characters** (portal guide). **What it does and how the agents work together** (slides: "essential for judges to understand & evaluate"), then the 1–3 standout points |

Final checks are in the [rubric.md checklist](rubric.md#pre-submit-compliance-checklist).

## Sample use cases (reference only)

The organizers' samples show the level of orchestration they expect. All use distinct roles plus a check loop:
- **Fact-Checking Agents:** extractor → parallel researchers (public sources) → verifier that sends researchers back when sources disagree.
- **Prior-Art Scout:** search agent (patents/papers APIs) → analyst ranks → critic challenges and resends with sharper terms.
- **Skeptical Debate Partner:** for/against agents in parallel → moderator scores rounds; the user can jump in.

"Bring your own idea" is the recommended path, scored on the same rubric. A-SDR is our own idea.
