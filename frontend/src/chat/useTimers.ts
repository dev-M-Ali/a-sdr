import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { listTimers, type Timer } from './client'

const MINE_KEY = 'asdr-my-chats'
const HIDDEN_KEY = 'asdr-hidden-timers'
const KEEP_IDS = 200
/** A focus within this long of the last fetch doesn't fetch again (the database can sleep). */
const REFETCH_GAP_MS = 30_000
/** Countdown labels refresh this often; the next due time has its own timeout. */
const TICK_MS = 30_000
const MAX_TIMEOUT_MS = 6 * 60 * 60 * 1000

function readIds(key: string): Set<string> {
  try {
    const saved: unknown = JSON.parse(localStorage.getItem(key) ?? '[]')
    return new Set(Array.isArray(saved) ? saved.filter((v) => typeof v === 'string') : [])
  } catch {
    return new Set()
  }
}

function writeIds(key: string, ids: Set<string>): void {
  try {
    localStorage.setItem(key, JSON.stringify([...ids].slice(-KEEP_IDS)))
  } catch {
    // Private mode or blocked storage: the badge then counts only the open chat.
  }
}

/** Marks a chat as this browser's (started or opened here), for the badge and toasts. */
export function rememberChat(chatId: string): void {
  const ids = readIds(MINE_KEY)
  if (ids.has(chatId)) return
  ids.add(chatId)
  writeIds(MINE_KEY, ids)
}

const dueTime = (timer: Timer) => new Date(timer.due_at).getTime()

export interface TimersView {
  /** Every listed timer, as the server sent it (null until the first answer). */
  timers: Timer[] | null
  /** The last fetch failed (the list may be stale or missing). */
  failed: boolean
  now: number
  /** Due, pending and not hidden: this browser's chats first. */
  due: Timer[]
  upcoming: Timer[]
  recent: Timer[]
  /** How many due timers belong to this browser's chats (the badge). */
  dueMine: number
  isMine: (timer: Timer) => boolean
  /** A timer of this browser's chats that came due while the page was open. */
  toast: Timer | null
  dismissToast: () => void
  hide: (timerId: string) => void
  refresh: () => void
}

/**
 * Every visitor's timers (D-054: public). The clock runs in the browser: the list is fetched on
 * ready, on focus and when asked (after a run sets or runs a timer), never polled (D-019).
 */
export function useTimers({
  enabled,
  openChatId,
}: {
  enabled: boolean
  openChatId: string | null
}): TimersView {
  const [timers, setTimers] = useState<Timer[] | null>(null)
  const [failed, setFailed] = useState(false)
  const [now, setNow] = useState(() => Date.now())
  const [hidden, setHidden] = useState(() => readIds(HIDDEN_KEY))
  const [mine, setMine] = useState(() => readIds(MINE_KEY))
  const [toast, setToast] = useState<Timer | null>(null)
  const [version, refresh] = useState(0)
  const lastFetch = useRef(0)
  // Timers seen while not yet due: one of them coming due while the page is open gets a toast.
  const waiting = useRef(new Set<string>())

  useEffect(() => {
    if (!enabled) return
    let cancelled = false
    lastFetch.current = Date.now()
    void listTimers().then((result) => {
      if (cancelled) return
      setFailed(!result.ok)
      if (!result.ok) return
      const at = Date.now()
      waiting.current = new Set(
        result.data.filter((t) => t.status === 'pending' && dueTime(t) > at).map((t) => t.id),
      )
      setTimers(result.data)
      setMine(readIds(MINE_KEY))
      setNow(at)
    })
    return () => {
      cancelled = true
    }
  }, [enabled, version])

  const isMine = useCallback(
    (timer: Timer) => timer.chat_id === openChatId || mine.has(timer.chat_id),
    [mine, openChatId],
  )

  // The clock moves only here: a timer of this browser's chats that has just come due while
  // the page was open gets the toast (one fetched already due only shows in the badge).
  const latest = useRef({ timers, hidden, isMine })
  useEffect(() => {
    latest.current = { timers, hidden, isMine }
  })
  const advance = useCallback(() => {
    const at = Date.now()
    setNow(at)
    const { timers: list, hidden: hiddenIds, isMine: ours } = latest.current
    for (const timer of list ?? []) {
      if (!waiting.current.has(timer.id) || dueTime(timer) > at) continue
      waiting.current.delete(timer.id)
      if (timer.status === 'pending' && !hiddenIds.has(timer.id) && ours(timer)) setToast(timer)
    }
  }, [])

  // Focus or a tab coming back: re-read the clock, and the list if it's not fresh.
  useEffect(() => {
    if (!enabled) return
    const wake = () => {
      if (document.visibilityState === 'hidden') return
      advance()
      if (Date.now() - lastFetch.current >= REFETCH_GAP_MS) refresh((n) => n + 1)
    }
    window.addEventListener('focus', wake)
    document.addEventListener('visibilitychange', wake)
    const tick = setInterval(advance, TICK_MS)
    return () => {
      window.removeEventListener('focus', wake)
      document.removeEventListener('visibilitychange', wake)
      clearInterval(tick)
    }
  }, [enabled, advance])

  // Wake exactly when the next timer comes due.
  useEffect(() => {
    const next = (timers ?? [])
      .filter((t) => t.status === 'pending' && dueTime(t) > now)
      .reduce((soonest, t) => Math.min(soonest, dueTime(t)), Infinity)
    if (!Number.isFinite(next)) return
    const timeout = setTimeout(advance, Math.min(next - now + 50, MAX_TIMEOUT_MS))
    return () => clearTimeout(timeout)
  }, [timers, now, advance])

  const hide = useCallback((timerId: string) => {
    setHidden((current) => {
      const next = new Set(current).add(timerId)
      writeIds(HIDDEN_KEY, next)
      return next
    })
    setToast((current) => (current?.id === timerId ? null : current))
  }, [])

  const view = useMemo(() => {
    const list = timers ?? []
    const pending = list.filter((t) => t.status === 'pending')
    const due = pending.filter((t) => dueTime(t) <= now && !hidden.has(t.id))
    due.sort((a, b) => Number(isMine(b)) - Number(isMine(a)))
    return {
      due,
      upcoming: pending.filter((t) => dueTime(t) > now),
      recent: list.filter((t) => t.status === 'ran'),
      dueMine: due.filter(isMine).length,
    }
  }, [timers, now, hidden, isMine])

  return {
    timers,
    failed,
    now,
    ...view,
    isMine,
    toast,
    dismissToast: useCallback(() => setToast(null), []),
    hide,
    refresh: useCallback(() => refresh((n) => n + 1), []),
  }
}
