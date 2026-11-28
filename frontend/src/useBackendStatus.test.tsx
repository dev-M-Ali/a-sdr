import { act, renderHook } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { useBackendStatus } from './useBackendStatus'

const healthy: typeof fetch = () =>
  Promise.resolve(new Response(JSON.stringify({ status: 'ok', commit: 'dev' })))
const asleep: typeof fetch = () => Promise.reject(new TypeError('Failed to fetch'))

describe('useBackendStatus', () => {
  beforeEach(() => vi.useFakeTimers())
  afterEach(() => vi.useRealTimers())

  it('is ready as soon as /health answers', async () => {
    const fetchImpl = vi.fn(healthy)
    const { result } = renderHook(() => useBackendStatus({ fetchImpl }))
    expect(result.current.status).toBe('waking')
    await act(() => vi.advanceTimersByTimeAsync(0))
    expect(result.current.status).toBe('ready')
    expect(fetchImpl).toHaveBeenCalledWith(expect.stringMatching(/\/health$/), expect.anything())
  })

  it('reports whether web search is configured on the backend', async () => {
    const { result } = renderHook(() => useBackendStatus({ fetchImpl: healthy }))
    expect(result.current.search).toBe(false)
    await act(() => vi.advanceTimersByTimeAsync(0))
    expect(result.current.search).toBe(false) // /health didn't say "configured"

    const withSearch: typeof fetch = () =>
      Promise.resolve(new Response(JSON.stringify({ status: 'ok', search: 'configured' })))
    const configured = renderHook(() => useBackendStatus({ fetchImpl: withSearch }))
    await act(() => vi.advanceTimersByTimeAsync(0))
    expect(configured.result.current.search).toBe(true)
  })

  it('keeps waking through failures, then wakes when the backend answers', async () => {
    const fetchImpl = vi.fn(asleep)
    const { result } = renderHook(() => useBackendStatus({ fetchImpl }))
    await act(() => vi.advanceTimersByTimeAsync(30_000))
    expect(result.current.status).toBe('waking')
    expect(fetchImpl.mock.calls.length).toBeGreaterThan(5)

    fetchImpl.mockImplementation(healthy)
    await act(() => vi.advanceTimersByTimeAsync(3_000))
    expect(result.current.status).toBe('ready')
  })

  it('treats a non-ok answer (Render waking proxy) as still waking', async () => {
    const fetchImpl = vi.fn(() => Promise.resolve(new Response('starting', { status: 503 })))
    const { result } = renderHook(() => useBackendStatus({ fetchImpl }))
    await act(() => vi.advanceTimersByTimeAsync(10_000))
    expect(result.current.status).toBe('waking')
  })

  it('aborts a hanging try after the per-try timeout', async () => {
    let aborted = 0
    const fetchImpl = vi.fn(
      (_url: RequestInfo | URL, init?: RequestInit) =>
        new Promise<Response>((_, reject) => {
          init?.signal?.addEventListener('abort', () => {
            aborted += 1
            reject(new DOMException('aborted', 'AbortError'))
          })
        }),
    )
    renderHook(() => useBackendStatus({ fetchImpl }))
    await act(() => vi.advanceTimersByTimeAsync(5_000))
    expect(aborted).toBe(1)
  })

  it('offers "try again" after 90 s, and retrying starts over', async () => {
    const fetchImpl = vi.fn(asleep)
    const { result } = renderHook(() => useBackendStatus({ fetchImpl }))
    await act(() => vi.advanceTimersByTimeAsync(91_000))
    expect(result.current.status).toBe('failed')

    fetchImpl.mockImplementation(healthy)
    act(() => result.current.retry())
    expect(result.current.status).toBe('waking')
    await act(() => vi.advanceTimersByTimeAsync(0))
    expect(result.current.status).toBe('ready')
  })
})
