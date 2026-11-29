import { API_BASE_URL } from '../api'
import type { Email } from './events'

export interface ChatSummary {
  id: string
  title: string
  created_at: string | null
  /** The recorded run's label (D-057); null for every other chat. */
  recorded?: string | null
}

/** Refusals that aren't about our capacity: retrying or rewording fixes them, not a recording.
 * (`other` stays in: the page never sends the empty input it refuses, so it is a failed run.) */
const NOT_CAPACITY = new Set([
  'input_too_long',
  'chat_busy',
  'not_found',
  'recorded_chat',
  'timer_ran',
  'timer_not_found',
])

/** Whether a refusal or a failed run offers the recorded run instead (D-057). A message with no
 * kind means the backend couldn't be reached, so a recording couldn't load either. */
export const offersRecording = (kind: string | undefined): boolean =>
  kind !== undefined && !NOT_CAPACITY.has(kind)

export type ApiResult<T> =
  | { ok: true; data: T }
  | { ok: false; message: string; kind?: string; chatId?: string }

const UNREACHABLE = "Couldn't reach A-SDR. Check your connection and try again."
const GENERIC = 'Something went wrong. Please try again.'

async function request<T>(path: string, init?: RequestInit): Promise<ApiResult<T>> {
  let response: Response
  try {
    response = await fetch(`${API_BASE_URL}${path}`, init)
  } catch {
    return { ok: false, message: UNREACHABLE }
  }
  let body: unknown = null
  try {
    body = await response.json()
  } catch {
    // An error page without JSON: fall through to the generic message.
  }
  if (response.ok) return { ok: true, data: body as T }
  const fields = typeof body === 'object' && body !== null ? (body as Record<string, unknown>) : {}
  const text = (key: string) => (typeof fields[key] === 'string' ? (fields[key] as string) : undefined)
  return {
    ok: false,
    message: text('message') ?? GENERIC,
    kind: text('error_kind'),
    chatId: text('chat_id'),
  }
}

function postJson<T>(path: string, payload: unknown): Promise<ApiResult<T>> {
  return request<T>(path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
}

export interface Started {
  chat_id: string
  run_id: string
}

// Bounded: an open chat's stream waits for this list (to know if it is the recorded run).
export const listChats = () =>
  request<ChatSummary[]>('/api/chats', { cache: 'no-store', signal: AbortSignal.timeout(8_000) })

/** One email on the Sandbox mail page. */
export interface OutboxEmail extends Email {
  id: number
  chat_id: string
  created_at: string | null
}

export const listOutbox = () => request<OutboxEmail[]>('/api/outbox', { cache: 'no-store' })

/** The browser's IANA time zone, so the agent can resolve "tomorrow at 9" (D-054). */
export function timeZone(): string | undefined {
  try {
    return Intl.DateTimeFormat().resolvedOptions().timeZone || undefined
  } catch {
    return undefined
  }
}

export const createChat = (text: string, visitorId: string) =>
  postJson<Started>('/api/chats', { text, visitor_id: visitorId, tz: timeZone() })

export const sendMessage = (chatId: string, text: string, visitorId: string) =>
  postJson<Started>(`/api/chats/${chatId}/messages`, {
    text,
    visitor_id: visitorId,
    tz: timeZone(),
  })

/** One timer in the bell's panel (D-054: every visitor's). Times are UTC ISO strings. */
export interface Timer {
  id: string
  chat_id: string
  chat_title: string
  label: string
  prompt: string
  due_at: string
  status: 'pending' | 'ran'
  ran_chat_id: string | null
  ran_at: string | null
}

export const listTimers = () => request<Timer[]>('/api/timers', { cache: 'no-store' })

export const runTimer = (timerId: string, visitorId: string) =>
  postJson<Started>(`/api/timers/${timerId}/run`, { visitor_id: visitorId, tz: timeZone() })

export const eventsUrl = (chatId: string, after: number) =>
  `${API_BASE_URL}/api/chats/${chatId}/events?after=${after}`

const VISITOR_KEY = 'asdr-visitor-id'
let fallbackVisitor: string | null = null

/** A random id for this browser, for the per-browser run limit (D-045). Not personal data. */
export function visitorId(): string {
  try {
    const saved = localStorage.getItem(VISITOR_KEY)
    if (saved && /^[A-Za-z0-9-]{8,64}$/.test(saved)) return saved
    const fresh = crypto.randomUUID()
    localStorage.setItem(VISITOR_KEY, fresh)
    return fresh
  } catch {
    fallbackVisitor ??= crypto.randomUUID()
    return fallbackVisitor
  }
}
