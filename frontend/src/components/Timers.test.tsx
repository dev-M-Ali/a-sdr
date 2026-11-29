import { act, fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import App from '../App'
import type { Timer } from '../chat/client'
import { chatReducer, initialChatState, relativeTime } from '../chat/events'
import { TimerCard } from './TimerCard'

const MINE = '0b6f2c1e-1111-4222-8333-944455556666'
const OTHER = '0b6f2c1e-2222-4222-8333-944455556666'
const NOW = new Date('2026-11-29T10:00:00Z').getTime()

class FakeEventSource {
  onmessage: ((event: MessageEvent<string>) => void) | null = null
  onerror: (() => void) | null = null
  close() {}
}

const json = (body: unknown, status = 200) =>
  Promise.resolve(new Response(JSON.stringify(body), { status }))

function timer(overrides: Partial<Timer>): Timer {
  return {
    id: 't1',
    chat_id: MINE,
    chat_title: 'Formlabs',
    label: 'Follow-up to Formlabs',
    prompt: 'Send L1 a follow-up email',
    due_at: new Date(NOW - 60_000).toISOString(),
    status: 'pending',
    ran_chat_id: null,
    ran_at: null,
    ...overrides,
  }
}

function backend(timers: Timer[], run?: () => Promise<Response>) {
  const calls: { url: string; body?: unknown }[] = []
  const fetch = vi.fn((url: string, init?: RequestInit) => {
    calls.push({ url, body: init?.body ? JSON.parse(String(init.body)) : undefined })
    if (url.endsWith('/health')) return json({ status: 'ok', search: 'configured' })
    if (url.endsWith('/api/timers')) return json(timers)
    if (url.includes('/api/timers/') && url.endsWith('/run')) {
      return run ? run() : json({ chat_id: MINE, run_id: 'r2' }, 202)
    }
    if (url.endsWith('/api/chats')) return json([])
    return Promise.reject(new TypeError('unexpected request'))
  })
  return { fetch, calls }
}

const renderApp = () =>
  render(<App EventSourceImpl={FakeEventSource as unknown as typeof EventSource} />)

describe('timers (M5)', () => {
  beforeEach(() => {
    vi.useFakeTimers({ toFake: ['Date', 'setTimeout', 'clearTimeout', 'setInterval'] })
    vi.setSystemTime(NOW)
    localStorage.clear()
    localStorage.setItem('asdr-my-chats', JSON.stringify([MINE]))
    window.location.hash = ''
  })
  afterEach(() => {
    vi.useRealTimers()
    vi.unstubAllGlobals()
  })

  it('shows a bell next to Connected whose badge counts only this browser’s due timers', async () => {
    const { fetch } = backend([
      timer({}),
      timer({ id: 't2', chat_id: OTHER, chat_title: 'Gymshark', label: 'Someone else’s' }),
      timer({ id: 't3', label: 'Next week', due_at: new Date(NOW + 7 * 86_400_000).toISOString() }),
    ])
    vi.stubGlobal('fetch', fetch)
    renderApp()
    await act(() => vi.advanceTimersByTimeAsync(10))
    const bell = screen.getByRole('button', { name: 'Timers, 1 due' })
    expect(bell.parentElement?.parentElement?.textContent).toContain('Connected')

    fireEvent.click(bell)
    const panel = screen.getByRole('dialog', { name: 'Timers' })
    expect(within(panel).getByText('Due now')).toBeTruthy()
    expect(within(panel).getByText('Other visitors')).toBeTruthy()
    expect(within(panel).getByText('Someone else’s')).toBeTruthy() // everyone's (D-054)
    expect(within(panel).getByText('Scheduled')).toBeTruthy()
    expect(within(panel).getByRole('button', { name: 'Run now' })).toBeTruthy()

    fireEvent.click(within(panel).getAllByRole('button', { name: 'Hide' })[0])
    expect(screen.getByRole('button', { name: 'Timers' })).toBeTruthy() // badge gone
    fireEvent.keyDown(document, { key: 'Escape' })
    expect(screen.queryByRole('dialog')).toBeNull()
  })

  it('runs a timer with the browser’s time zone and opens its chat', async () => {
    const { fetch, calls } = backend([timer({})])
    vi.stubGlobal('fetch', fetch)
    renderApp()
    await act(() => vi.advanceTimersByTimeAsync(10))
    fireEvent.click(screen.getByRole('button', { name: 'Timers, 1 due' }))
    await act(async () => {
      fireEvent.click(screen.getByRole('button', { name: 'Run' }))
      await vi.advanceTimersByTimeAsync(10)
    })
    const run = calls.find((c) => c.url.endsWith('/api/timers/t1/run'))
    expect(run?.body).toMatchObject({ visitor_id: expect.any(String), tz: expect.any(String) })
    expect(window.location.hash).toBe(`#/chat/${MINE}`)
  })

  it('says so when another visitor already ran it', async () => {
    const ran = () =>
      json({ error_kind: 'timer_ran', message: 'This timer has already run.', chat_id: OTHER }, 409)
    vi.stubGlobal('fetch', backend([timer({})], ran).fetch)
    renderApp()
    await act(() => vi.advanceTimersByTimeAsync(10))
    fireEvent.click(screen.getByRole('button', { name: 'Timers, 1 due' }))
    await act(async () => {
      fireEvent.click(screen.getByRole('button', { name: 'Run' }))
      await vi.advanceTimersByTimeAsync(10)
    })
    expect(screen.getByRole('alert').textContent).toContain('already run')
    expect(window.location.hash).toBe(`#/chat/${OTHER}`)
  })

  it('pops a toast when one of this browser’s timers comes due, then hides it', async () => {
    const soon = timer({ due_at: new Date(NOW + 2 * 60_000).toISOString() })
    vi.stubGlobal('fetch', backend([soon]).fetch)
    renderApp()
    await act(() => vi.advanceTimersByTimeAsync(10))
    expect(screen.queryByText(/Timer due/)).toBeNull()

    await act(() => vi.advanceTimersByTimeAsync(2 * 60_000))
    expect(screen.getByText(/Timer due/).textContent).toContain('Follow-up to Formlabs')
    expect(screen.getByRole('button', { name: 'Timers, 1 due' })).toBeTruthy()

    await act(() => vi.advanceTimersByTimeAsync(16_000))
    expect(screen.queryByText(/Timer due/)).toBeNull()
  })

  it('says so with a Retry when the timers list fails, instead of loading forever', async () => {
    let fail = true
    const ok = backend([timer({})]).fetch
    vi.stubGlobal(
      'fetch',
      vi.fn((url: string, init?: RequestInit) =>
        fail && url.endsWith('/api/timers')
          ? json({ error_kind: 'unavailable', message: 'Try again.' }, 503)
          : ok(url, init),
      ),
    )
    renderApp()
    await act(() => vi.advanceTimersByTimeAsync(10))
    fireEvent.click(screen.getByRole('button', { name: 'Timers' }))
    await act(() => vi.advanceTimersByTimeAsync(10))
    expect(screen.getByText(/Couldn't load the timers/)).toBeTruthy()
    fail = false
    await act(async () => {
      fireEvent.click(screen.getByRole('button', { name: 'Retry' }))
      await vi.advanceTimersByTimeAsync(10)
    })
    expect(screen.getByText('Follow-up to Formlabs')).toBeTruthy()
  })

  it('shows no toast for timers already due when the page opens', async () => {
    vi.stubGlobal('fetch', backend([timer({})]).fetch)
    renderApp()
    await act(() => vi.advanceTimersByTimeAsync(60_000))
    expect(screen.queryByText(/Timer due/)).toBeNull()
  })
})

describe('timer events', () => {
  it('adds a timer card and a schedule_timer node, and marks scheduled messages', () => {
    let state = chatReducer(initialChatState, {
      type: 'event',
      event: {
        id: 1,
        run_id: 'r1',
        type: 'timer',
        timer_id: 't1',
        label: 'Follow-up',
        prompt: 'p',
        due_at: '2026-12-02T04:00:00+00:00',
        new_chat: false,
      },
    })
    expect(state.items[0]).toMatchObject({ kind: 'timer', timer: { timerId: 't1' } })
    expect(state.tools[0]).toMatchObject({ tool: 'schedule_timer', agent: 'main', status: 'ok' })

    state = chatReducer(state, {
      type: 'event',
      event: {
        id: 2,
        run_id: 'r2',
        type: 'user_message',
        text: 'Send L1 a follow-up',
        scheduled: { timer_id: 't1', label: 'Follow-up', set_at: null },
      },
    })
    expect(state.items[1]).toMatchObject({ kind: 'user', scheduled: true })
  })

  it('writes relative times plainly', () => {
    expect(relativeTime(new Date(NOW + 3 * 86_400_000).toISOString(), NOW)).toBe('in 3 days')
    expect(relativeTime(new Date(NOW + 2 * 60_000).toISOString(), NOW)).toBe('in 2 min')
    expect(relativeTime(new Date(NOW - 5 * 60_000).toISOString(), NOW)).toBe('5 min ago')
    expect(relativeTime(new Date(NOW + 10_000).toISOString(), NOW)).toBe('in under a minute')
    expect(relativeTime(new Date(NOW - 10_000).toISOString(), NOW)).toBe('just now')
  })
})

describe('TimerCard in a replay', () => {
  it('says the timer ran in this chat once the timers list has forgotten it (D-057)', () => {
    const info = {
      timerId: 't1',
      label: 'Follow-up to Gymshark',
      prompt: 'Send L1 a follow-up',
      dueAt: new Date(NOW - 3 * 86_400_000).toISOString(),
      newChat: false,
    }
    const props = { timer: info, listed: undefined, canRun: true, runningId: null, now: NOW }
    const noop = () => {}
    const { rerender } = render(<TimerCard {...props} onRun={noop} onOpenChat={noop} />)
    expect(screen.queryByText('Ran in this chat')).toBeNull()
    rerender(<TimerCard {...props} ranHere onRun={noop} onOpenChat={noop} />)
    expect(screen.getByText('Ran in this chat')).toBeTruthy()
    expect(screen.queryByRole('button')).toBeNull()
  })
})
