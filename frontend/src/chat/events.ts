/**
 * Public run events and the chat state built from them (contract: docs/agents/main-agent.md,
 * "Public events"). The reducer is pure and idempotent: replaying saved events after a refresh
 * or a reconnect gives the same screen.
 */

export type StepStatus = 'pending' | 'doing' | 'done'
export interface PlanStep {
  title: string
  status: StepStatus
}

export interface SourceRef {
  id: string
  title: string
  url: string
  domain: string
  published: string | null
}

export interface CheckedFact {
  id: string
  text: string
  quote: string
  source: SourceRef
  /** Added by the latest update_brief. */
  new?: boolean
}

export interface CheckedSignal extends CheckedFact {
  kind: string
  date: string | null
}

export type Verdict = 'strong' | 'possible' | 'weak' | 'insufficient_evidence'

export interface Brief {
  company: string
  website: string | null
  about: CheckedFact[]
  signals: CheckedSignal[]
  fit: { explanation: string; based_on: string[]; verdict: Verdict; ssi_services: string[] }
  angle: string
  gaps: string[]
}

export interface SourceCheck {
  verified: number
  total: number
  removed: { id: string; reason: string }[]
}

/** An email the Emailer sent to the app's Sandbox mail; it never reaches a real inbox (D-034). */
export interface Email {
  to_email: string
  to_name: string | null
  company: string
  subject: string
  body: string
  from: string
}

/** A decision-maker the Lead Finder verified on the web (D-050…D-052). */
export interface Lead {
  id: string
  name: string
  first_name: string
  position: string
  /** Masked (j•••@acme.com) unless the owner's SHOW_FULL_EMAILS toggle is on. */
  email: string
  verification_status: string
  quote: string
  source: SourceRef
}

export interface LeadsResult {
  company: string
  domain: string
  contacts: Lead[]
  check: { candidates: number; verified: number }
}

/** One rival firm on a battlecard, with facts checked against its sources (D-053). */
export interface Competitor {
  name: string
  website: string | null
  origin: 'named' | 'found'
  facts: CheckedFact[]
}

/** A "how SSI wins" point, based on lines of SSI's public profile. */
export interface WinPoint {
  id: string
  text: string
  basis: string[]
}

/** The Competitor Analyst's checked battlecard for a prospect (D-053). */
export interface Battlecard {
  prospect: string
  competitors: Competitor[]
  win_points: WinPoint[]
  gaps: string[]
  /** `removed` counts facts only; rivals and win points the check left out are `dropped`. */
  check: SourceCheck & { dropped?: { id: string; reason: string }[] }
}

export type HandoffStatus = 'working' | 'ok' | 'needs_input' | 'failed'

/** A prompt the main agent scheduled for later (D-054); due times are UTC ISO strings. */
export interface TimerInfo {
  timerId: string
  label: string
  prompt: string
  dueAt: string
  newChat: boolean
}

/** On a timer run's message: the prompt is the agent's own note, not the visitor's words. */
export interface Scheduled {
  timer_id: string
  label: string
  set_at: string | null
}

interface Saved {
  id: number
  run_id: string | null
}

export type PublicEvent =
  | (Saved & { type: 'user_message'; text: string; scheduled?: Scheduled })
  | (Saved & { type: 'run_started' })
  | (Saved & { type: 'plan'; steps: PlanStep[] })
  | (Saved & {
      type: 'tool_started'
      call_id: string
      tool: string
      summary: string
      /** The subagent that made the call; absent means the orchestrator. */
      agent?: string
    })
  | (Saved & {
      type: 'tool_finished'
      call_id: string
      status: 'ok' | 'failed'
      summary: string
      sources?: { id: string; title: string; url: string }[]
      agent?: string
    })
  | (Saved & { type: 'writing' })
  | { type: 'text_delta'; run_id: string; text: string; id?: undefined }
  | (Saved & { type: 'message'; text: string; partial: boolean })
  | (Saved & { type: 'brief'; brief: Brief; check: SourceCheck; updated?: boolean })
  | (Saved & { type: 'handoff_started'; call_id: string; agent: string; summary: string })
  | (Saved & {
      type: 'handoff_finished'
      call_id: string
      agent: string
      status: Exclude<HandoffStatus, 'working'>
      summary: string
    })
  | (Saved & { type: 'email'; email: Email })
  | (Saved & { type: 'leads' } & LeadsResult)
  | (Saved & { type: 'competitors'; named?: string[] } & Battlecard)
  | (Saved & {
      type: 'timer'
      timer_id: string
      label: string
      prompt: string
      due_at: string
      new_chat: boolean
    })
  | {
      // No id when the database was down as the run finished: it was only published.
      id?: number
      run_id: string | null
      type: 'run_finished'
      status: 'done' | 'failed' | 'interrupted'
      error_kind?: string
      message?: string
    }

export type ChatItem =
  | { kind: 'user'; id: number; text: string; scheduled?: boolean; timerId?: string }
  | { kind: 'assistant'; id: number; text: string; partial: boolean }
  | { kind: 'brief'; id: number; brief: Brief; check: SourceCheck; updated?: boolean }
  | { kind: 'email'; id: number; email: Email }
  | { kind: 'leads'; id: number; leads: LeadsResult }
  | { kind: 'battlecard'; id: number; battlecard: Battlecard }
  | { kind: 'notice'; id: number; text: string; errorKind?: string }
  | { kind: 'timer'; id: number; timer: TimerInfo }

export interface ToolCall {
  callId: string
  tool: string
  /** Who made the call: 'main' (the orchestrator) or a subagent such as 'lead_finder'. */
  agent: string
  summary: string
  status: 'working' | 'ok' | 'failed'
  /** What the call found ("5 results from 4 sites", "Search failed"), once it finishes. */
  result?: string
}

/** One handoff from the orchestrator to a subagent (docs/agents/README.md, "Handoff pattern"). */
export interface Handoff {
  callId: string
  agent: string
  /** The job, as the orchestrator described it ("Write to Sam Taylor at Acme"). */
  job: string
  status: HandoffStatus
  /** What came back ("Checks passed: …"), once it finishes. */
  result?: string
}

export interface ChatState {
  lastId: number
  items: ChatItem[]
  runId: string | null
  running: boolean
  streaming: string
  writing: boolean
  plan: PlanStep[]
  tools: ToolCall[]
  handoffs: Handoff[]
  /** The recorded run (D-057): the graph sums every turn instead of showing only the last. */
  sumTurns: boolean
}

export const initialChatState: ChatState = {
  lastId: 0,
  items: [],
  runId: null,
  running: false,
  streaming: '',
  writing: false,
  plan: [],
  tools: [],
  handoffs: [],
  sumTurns: false,
}

export type ChatAction =
  | { type: 'reset'; sumTurns?: boolean }
  | { type: 'event'; event: PublicEvent }

export function chatReducer(state: ChatState, action: ChatAction): ChatState {
  if (action.type === 'reset') return { ...initialChatState, sumTurns: action.sumTurns ?? false }
  const event = action.event
  if (event.type === 'text_delta') {
    if (!state.running || event.run_id !== state.runId) return state
    return { ...state, streaming: state.streaming + event.text }
  }
  if (event.id !== undefined && event.id <= state.lastId) return state // already applied
  const next = { ...state, lastId: event.id ?? state.lastId }

  switch (event.type) {
    case 'user_message':
      return {
        ...next,
        items: [
          ...state.items,
          {
            kind: 'user',
            id: event.id,
            text: event.text,
            ...(event.scheduled ? { scheduled: true, timerId: event.scheduled.timer_id } : {}),
          },
        ],
        runId: event.run_id,
        running: true,
        streaming: '',
        writing: false,
        plan: [],
        ...(state.sumTurns ? {} : { tools: [], handoffs: [] }),
      }
    case 'run_started':
      return { ...next, running: true }
    case 'plan':
      return { ...next, plan: event.steps }
    case 'tool_started':
      return {
        ...next,
        writing: false, // a refused save_brief, then more searches: not writing any more
        tools: [
          ...state.tools,
          {
            callId: event.call_id,
            tool: event.tool,
            agent: event.agent ?? 'main',
            summary: event.summary,
            status: 'working',
          },
        ],
      }
    case 'tool_finished':
      return {
        ...next,
        tools: state.tools.map((t) =>
          t.callId === event.call_id ? { ...t, status: event.status, result: event.summary } : t,
        ),
      }
    case 'writing':
      return { ...next, writing: true }
    case 'message':
      return {
        ...next,
        items: [
          ...state.items,
          { kind: 'assistant', id: event.id, text: event.text, partial: event.partial },
        ],
        streaming: '',
      }
    case 'brief':
      return {
        ...next,
        items: [
          ...state.items,
          {
            kind: 'brief',
            id: event.id,
            brief: event.brief,
            check: event.check,
            ...(event.updated ? { updated: true } : {}),
          },
        ],
        streaming: '',
        writing: false,
      }
    case 'handoff_started':
      return {
        ...next,
        handoffs: [
          ...state.handoffs,
          { callId: event.call_id, agent: event.agent, job: event.summary, status: 'working' },
        ],
      }
    case 'handoff_finished':
      return {
        ...next,
        handoffs: state.handoffs.map((h) =>
          h.callId === event.call_id ? { ...h, status: event.status, result: event.summary } : h,
        ),
      }
    case 'email':
      return {
        ...next,
        items: [...state.items, { kind: 'email', id: event.id, email: event.email }],
        streaming: '',
      }
    case 'leads': {
      const { company, domain, contacts, check } = event
      return {
        ...next,
        items: [
          ...state.items,
          { kind: 'leads', id: event.id, leads: { company, domain, contacts, check } },
        ],
        streaming: '',
      }
    }
    case 'competitors': {
      const { prospect, competitors, win_points, gaps, check } = event
      return {
        ...next,
        items: [
          ...state.items,
          {
            kind: 'battlecard',
            id: event.id,
            battlecard: { prospect, competitors, win_points, gaps, check },
          },
        ],
        streaming: '',
      }
    }
    case 'timer': {
      const timer: TimerInfo = {
        timerId: event.timer_id,
        label: event.label,
        prompt: event.prompt,
        dueAt: event.due_at,
        newChat: event.new_chat,
      }
      return {
        ...next,
        items: [...state.items, { kind: 'timer', id: event.id, timer }],
        // The orchestrator's tool node in the graph (ui.md).
        tools: [
          ...state.tools,
          {
            callId: `timer-${event.timer_id}`,
            tool: 'schedule_timer',
            agent: 'main',
            summary: event.label,
            status: 'ok',
            result: `Due ${formatLocal(event.due_at)}`,
          },
        ],
        streaming: '',
      }
    }
    case 'run_finished': {
      const failed = event.status !== 'done'
      return {
        ...next,
        running: false,
        writing: false,
        streaming: '',
        tools: state.tools.map((t) => (t.status === 'working' ? { ...t, status: 'failed' } : t)),
        handoffs: state.handoffs.map((h) =>
          h.status === 'working' ? { ...h, status: 'failed' } : h,
        ),
        items:
          failed && event.message
            ? [
                ...state.items,
                // An id-less notice gets a negative id, unique in the list (React key).
                {
                  kind: 'notice',
                  id: event.id ?? -1 - state.items.length,
                  text: event.message,
                  ...(event.error_kind ? { errorKind: event.error_kind } : {}),
                },
              ]
            : state.items,
      }
    }
    default:
      // An event type this page doesn't know yet (a newer backend): keep going.
      return next
  }
}

/** A UTC ISO time in the browser's local time: "Tue 1 Dec, 09:00" (D-054). */
export function formatLocal(iso: string, now: Date = new Date()): string {
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return iso
  const options: Intl.DateTimeFormatOptions = {
    weekday: 'short',
    day: 'numeric',
    month: 'short',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  }
  if (date.getFullYear() !== now.getFullYear()) options.year = 'numeric'
  return date.toLocaleString('en-GB', options)
}

/** How far a time is from now: "in 3 days", "in 2 min", "5 min ago", "in under a minute", "just now". */
export function relativeTime(iso: string, now: number = Date.now()): string {
  const diff = new Date(iso).getTime() - now
  const minutes = Math.round(Math.abs(diff) / 60_000)
  if (minutes < 1) return diff > 0 ? 'in under a minute' : 'just now'
  const [n, unit] =
    minutes < 60
      ? [minutes, 'min']
      : minutes < 60 * 36
        ? [Math.round(minutes / 60), Math.round(minutes / 60) === 1 ? 'hour' : 'hours']
        : [Math.round(minutes / 1440), Math.round(minutes / 1440) === 1 ? 'day' : 'days']
  return diff > 0 ? `in ${n} ${unit}` : `${n} ${unit} ago`
}
