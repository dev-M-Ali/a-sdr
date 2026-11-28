import { useCallback, useEffect, useRef, useState } from 'react'
import { API_BASE_URL } from './api'

export type BackendStatus = 'waking' | 'ready' | 'failed'

export interface BackendStatusOptions {
  /** Per-try timeout. */
  pingTimeoutMs?: number
  /** Pause between failed tries. */
  retryEveryMs?: number
  /** After this long without an answer, show "try again". */
  giveUpAfterMs?: number
  fetchImpl?: typeof fetch
}

/**
 * Wakes the backend on page load (ui.md, "Backend wake-up"). Render's free tier sleeps when idle
 * and takes ~30–60 s to start; while it starts, its proxy often answers without CORS headers, so
 * the browser sees a network error. Every failure therefore counts as "still waking".
 */
export function useBackendStatus({
  pingTimeoutMs = 5_000,
  retryEveryMs = 3_000,
  giveUpAfterMs = 90_000,
  fetchImpl = fetch,
}: BackendStatusOptions = {}) {
  const [status, setStatus] = useState<BackendStatus>('waking')
  const [attempt, setAttempt] = useState(0)
  const fetchRef = useRef(fetchImpl)
  useEffect(() => {
    fetchRef.current = fetchImpl
  }, [fetchImpl])

  useEffect(() => {
    let cancelled = false
    let retryTimer: ReturnType<typeof setTimeout> | undefined
    const startedAt = Date.now()

    const ping = async (): Promise<boolean> => {
      const controller = new AbortController()
      const timeout = setTimeout(() => controller.abort(), pingTimeoutMs)
      // Called as a plain function: `ref.current(...)` would bind `this` to the ref, and
      // browsers reject `fetch` called on anything but `window` ("Illegal invocation").
      const doFetch = fetchRef.current
      try {
        const response = await doFetch(`${API_BASE_URL}/health`, {
          signal: controller.signal,
          cache: 'no-store',
        })
        if (!response.ok) return false
        const body: unknown = await response.json()
        return typeof body === 'object' && body !== null && 'status' in body && body.status === 'ok'
      } catch {
        return false
      } finally {
        clearTimeout(timeout)
      }
    }

    const tryOnce = async () => {
      const ok = await ping()
      if (cancelled) return
      if (ok) {
        setStatus('ready')
      } else if (Date.now() - startedAt >= giveUpAfterMs) {
        setStatus('failed')
      } else {
        retryTimer = setTimeout(() => void tryOnce(), retryEveryMs)
      }
    }

    void tryOnce()
    return () => {
      cancelled = true
      clearTimeout(retryTimer)
    }
  }, [attempt, pingTimeoutMs, retryEveryMs, giveUpAfterMs])

  const retry = useCallback(() => {
    setStatus('waking')
    setAttempt((n) => n + 1)
  }, [])
  return { status, retry }
}
