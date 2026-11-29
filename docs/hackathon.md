# Agent-A-Thon 2026: event context

Source: the organizers' updated kickoff slides ([official/](official/), local only) and https://ssi-ai-hackathon.vercel.app. **Where they differ, the slides win.** Scoring and rules live in [rubric.md](rubric.md); hard rules in [CLAUDE.md](../CLAUDE.md#hard-rules).

## The event

- **Organizer:** SSI. One builder, one multi-agent system, shipped live.
- **Judges:** technical and commercial stakeholders. They open each entry from the portal, try it, and score it. There is no presentation slot: assume nobody is there to explain the app.
- **Submissions close Mon 30 Nov 14:00 PKT.** Resubmitting is allowed; the latest submission is evaluated. We submit once, at the end (D-010).
- The app must **stay deployed and working until winners are announced** (~mid-December). Judges open the live URL directly.

## Tools and platform

| Area | What the event provides or allows |
|---|---|
| Build tools | Cursor or Claude Code (licensed org-wide). Accept Edits mode. |
| Languages | JavaScript/TypeScript (Next.js) or Python (FastAPI or Flask, e.g. with LangGraph). |
| Agent frameworks | Optional. "Agents can be plain code"; LangGraph or the Vercel AI SDK are optional helpers. |
| Models | Claude, through a personal **LiteLLM** key (SSI's OpenAI-compatible gateway, used via the `openai` library). Two models; see below. |
| Hosting | Vercel recommended (free Hobby plan, auto-deploy on push to `main`). **Any public host works** (confirmed in the slides). Ours: Vercel (frontend) + Render (backend), D-017. Streamlit/Gradio only on hosts that support them (not Vercel). |

### LiteLLM

From the kickoff slides unless noted:

| Item | Value |
|---|---|
| Models | `claude-sonnet-5-5`: planning, reasoning, tool use. `claude-haiku` (Haiku 5.5): fast and cheap, for simple steps. **No image model.** |
| **Budget** | **$25 in total. It doesn't refill, and it must also cover judging** (live calls until mid-December). Development test calls spend it too. Claude Code / Cursor usage is separate. |
| Limits | **60 requests a minute** per key, shared by every judge using the app at once (D-009). The key is valid until about 29 Dec. |
| Base URL | In the slides and the organizers' email. It goes in an env var only, never in the public repo. |

- Env vars from the guide: `LITELLM_BASE_URL` (ends in `/v1`), `LITELLM_API_KEY` (`sk-…`), `LITELLM_MODEL`. We use the first two; **there is no `LITELLM_MODEL`**: each agent's model comes from a `MODEL_*` variable with a code default (D-032). Every env var we use is listed, names only, in [`.env.example`](../.env.example).
- Keep the values exactly as sent, including the `/v1`.
- Check access (the owner runs this, since it uses the key) with `curl.exe <LITELLM_BASE_URL>/models -H "Authorization: Bearer <LITELLM_API_KEY>"` (use `curl.exe` in PowerShell). Claude runs gateway tests only through a script that reads the env vars by name and never prints them. It lists model **names** only; the behaviour is in the test results below.
- Secrecy rules: [CLAUDE.md](../CLAUDE.md#hard-rules). Slides: "A key in the repo can take your entry out of the running." Anything named `NEXT_PUBLIC_*` is shipped to every visitor's browser; with Vite (D-017) the same applies to `VITE_*`.
- Anyone who finds the URL spends our budget. The organizers suggest "a simple passcode box in front of your app" as a stretch goal. We add no gate (D-007); the URL stays private until submission (D-010).

### Gateway test results

Run on 2026-11-28 by the owner, with curl and the `.env.local` values; it cost well under $0.20. The results rewrote [engineering.md's gateway rules](engineering.md#gateway-and-api-rules) and decided the framework (D-015).

**How the gateway works**
- Besides the OpenAI format, it serves the **Anthropic format** at `<LITELLM_BASE_URL>/messages` (header `x-api-key`, same key). We use that (D-015). The Anthropic SDK adds `/v1/messages` itself, so its base URL is `LITELLM_BASE_URL` without the trailing `/v1`.
- Behind LiteLLM, **Claude runs on AWS Bedrock**; LiteLLM translates our requests. `claude-haiku` is Haiku 5.5.
- **A function tool named exactly `web_search` never reaches Haiku** (found 2026-11-29, M3): the request carries it, but Haiku answers that no search tool exists; the same tool named `search_web` works. Sonnet sees `web_search` normally. So any Haiku agent registers the shared search tool under another name (the Lead Finder uses `search_web`).
- Non-streamed responses report the alias as `model`. The streamed `message_start` event reports an **internal AWS identifier** instead, which must never reach the browser ([Security](engineering.md#security)).
- Features that exist only on Anthropic's own API (built-in web search and fetch, the Files API, server-side fallbacks) are probably unavailable on this route. Untested; we don't plan to use them.

| Check | Result |
|---|---|
| Anthropic-format call | ✅ Works |
| `output_config.effort` | ✅ Reaches the model: an invalid value is rejected upstream, and `low` works |
| `thinking` setting | ✅ Reaches the model: `disabled` returns a 400 on Sonnet 5.5, as documented |
| Forced `tool_choice` (`any`) on Sonnet 5.5 | 400, as documented |
| Parallel tool calls, two-turn loop | ✅ Two `tool_use` blocks, then the final answer |
| Thinking in a tool loop | ✅ Thinking blocks (summary + signature) come back; sent back unchanged, the model uses them. **A damaged block is dropped silently** (no error): the model thinks again, at about 5× the output tokens |
| Adaptive thinking | Skips thinking on easy steps even at `high` effort. `display: "summarized"` returns a readable summary |
| JSON output (`output_config.format`) | Haiku (curl, no tools): pure JSON. Sonnet 5.5: schema-shaped JSON inside a ```` ```json ```` fence, so **not guaranteed**. With a tool loop through Pydantic AI, Haiku's failed validation: see the M0 checks below |
| Streaming | ✅ Standard Anthropic events, about 4 tokens per chunk |
| Error bodies | `{"error":{"message":"<provider message>…","code":"400"}}`, with no key or base URL in them |
| Latency (short steps) | Haiku 1–2.5 s; Sonnet 1.5–2.5 s, about 5 s when it thinks at `high` |

**M0 checks** (2026-11-28, `backend/scripts/gateway_check.py --rate-limit`, through Pydantic AI and our `app/llm.py`; the run cost about $0.01):

| Check | Result |
|---|---|
| Auth on `/messages` | ✅ The Anthropic SDK sends `Authorization: Bearer <key>`; the gateway accepts it |
| Tool call → structured output, as an **output tool** (`tool_choice: auto`) | ✅ Haiku and Sonnet 5.5: tool called, output validated, 2 requests each |
| Structured output as **native JSON** (`output_config.format`) | Sonnet 5.5 ✅ (Pydantic AI strips the fence). **Haiku ❌: failed validation twice.** So the app uses output tools on both models (D-030) |
| Thinking blocks in a tool loop through Pydantic AI | ✅ The loop completes with a thinking block in the history (Sonnet). Byte-for-byte replay wasn't checked; Pydantic AI replays history as returned |
| Prompt caching (`anthropic_cache_instructions`, Haiku, ~13k-token prefix) | ✅ First call writes 13,262 cached tokens; the second reads 13,262 |
| Rate limit (65 calls at once, no retries) | 49 × 200, 16 × 429. **No `retry-after` header.** Body: `{"error":{"message":"litellm.RateLimitError: Rate limit exceeded for api_key: <hash>. … Limit resets at: <YYYY-MM-DD HH:MM:SS> UTC","type":"throttling_error","code":"429"}}`. Our retry layer waits until that reset time (capped at 20 s) |
| Budget-exceeded error | *Unverified* (can't be triggered safely). LiteLLM's docs describe a 400 whose message mentions the budget; code treats any error mentioning "budget" as fatal, never retried |
| `strict: true` on tools; output field named `reasoning` | Not checked: Pydantic AI validates tool arguments anyway, and engineering.md already bans `reasoning` fields |
| Pydantic AI and `claude-haiku` | `claude-haiku` is a gateway alias Pydantic AI doesn't recognise, so `app/llm.py` gives it Haiku 5.5's profile explicitly |

## Platform limits

From the event guide, for Vercel's free plan (other hosts have different limits). Our backend runs on Render (D-017), so the request-time row applies only to the frontend; Render's free-tier limits are in D-017. They shape the architecture (scheduler, memory, long agent chains). The $25 budget and 60 requests/min (above) apply on any host.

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
- **Our setup (D-017):**
  - **Vercel** serves the frontend: Root Directory `frontend`, Vite preset, one env var, `VITE_API_BASE_URL` (the Render URL; not a secret).
  - **Render** runs the backend from [`render.yaml`](../render.yaml) (Blueprint, free plan, region Singapore like Neon). The secrets, named there with `sync: false`, go only into Render's env-var screen.
  - Vercel deploys every push to `main` and builds preview URLs for other branches (the backend's CORS doesn't allow them). **Render redeploys only when a push changes `backend/`** (its root directory), so its commit can lag behind `main`; the smoke test accepts that when nothing under `backend/` changed since.
  - After each deploy, run the smoke test ([CLAUDE.md](../CLAUDE.md#stack-at-a-glance)).
- **First deploy, step by step** (the owner, O-24):
  1. **Merge:** with every quality gate passing, merge `M0-foundation` into `main` and push `main`.
  2. **Render:** New → Blueprint → pick the repo; it reads `render.yaml`. It asks for the `sync: false` values: paste `LITELLM_BASE_URL`, `LITELLM_API_KEY`, `DATABASE_URL` (Neon, pooled) exactly as in `.env.local`. For `FRONTEND_ORIGINS`, enter a placeholder (`https://example.invalid`) for now. Apply, wait for the deploy, then open `https://<service>.onrender.com/health`: expect `"status":"ok"`, `"db":"ready"` (`"pending"` for the first few seconds while migrations run is normal), `"llm":"configured"`.
  3. **Vercel:** Add New → Project → import the repo. Project name = the public `<name>.vercel.app`. Root Directory `frontend` (Vite is detected). Env var `VITE_API_BASE_URL` = the Render URL, no trailing slash, for Production and Preview. Deploy. In Settings → Deployment Protection, make sure **Production** isn't protected (judges must not hit a login).
  4. **Render again:** set `FRONTEND_ORIGINS` to `https://<name>.vercel.app` (no trailing slash) and save; Render redeploys.
  5. **Smoke test**, from `backend/`: `uv run python scripts/smoke.py --frontend https://<name>.vercel.app --backend https://<service>.onrender.com`. Every check must pass.
  6. Open the Vercel URL in a private window: the shell loads with no login and the wake-up banner turns into "Connected". Then sign off M0. Don't write the live URLs into the repo until M9 (D-028).
- **`render.yaml` changes reach Render through the Blueprint**, not the git push alone: after a push that changes it (M1 added `TAVILY_API_KEY` and a graceful-shutdown flag on the start command), open the Blueprint in Render and apply the sync; a new `sync: false` variable then asks for its value there.
- **Client IP for the visitor limits (D-045):** the backend reads `CF-Connecting-IP`, then `True-Client-IP`, then the rightmost `X-Forwarded-For` entry (the one the nearest proxy appends; the leftmost is whatever the client sent). Render's own docs don't say which it sets. A log line per run request names the header used and a salted key (never the address), so a forged header shows up as a changing key (checked in M1-T7). Render is behind Cloudflare: a request that sends its own `CF-Connecting-IP` is refused with 403 (error 1000), so that header can't be forged (seen 2026-11-28).
- **Changing an env var requires a redeploy.** A wrong `MODEL_*` value fails the Render deploy at start-up while the previous version keeps serving, so check the deploy's events after changing one.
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
