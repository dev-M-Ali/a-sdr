import { API_BASE_URL } from '../api'
import type { Email } from './events'

export interface ChatSummary {
  id: string
  title: string
  created_at: string | null
}

export type ApiResult<T> = { ok: true; data: T } | { ok: false; message: string }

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
  const message =
    typeof body === 'object' && body !== null && 'message' in body && typeof body.message === 'string'
      ? body.message
      : GENERIC
  return { ok: false, message }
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

export const listChats = () => request<ChatSummary[]>('/api/chats', { cache: 'no-store' })

/** One saved email on the Outbox page. */
export interface OutboxEmail extends Email {
  id: number
  chat_id: string
  created_at: string | null
}

export const listOutbox = () => request<OutboxEmail[]>('/api/outbox', { cache: 'no-store' })

export const createChat = (text: string, visitorId: string) =>
  postJson<Started>('/api/chats', { text, visitor_id: visitorId })

export const sendMessage = (chatId: string, text: string, visitorId: string) =>
  postJson<Started>(`/api/chats/${chatId}/messages`, { text, visitor_id: visitorId })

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
